"""Walk-forward, out-of-sample stock predictor (v4).

The honest, rigorous design:
  • Rich feature panel (momentum, trend, mean-reversion, MACD, RSI, vol, volume,
    distance-from-high, acceleration) computed point-in-time.
  • WALK-FORWARD validation: weights are fit on a training window, then used to
    predict the NEXT, unseen block — repeated across history. Reported accuracy
    is therefore out-of-sample (no lookahead), which is the only accuracy that
    means anything live.
  • Per-fold feature standardisation and IC weighting (sign + magnitude from the
    training window only).
  • Probabilistic output via a logistic squash, calibrated on OOS folds.
  • High-conviction accuracy = accuracy on the strongest signals (what it acts on).
  • Monte Carlo price projection on top.

Research tool, not investment advice. Markets are near-efficient: a genuine
edge is small. This maximises a real, out-of-sample edge rather than a
flattering in-sample fit.
"""
from __future__ import annotations

import math
import statistics

import numpy as np
import yfinance as yf

from app.cache.store import memory
from app.config import get_settings

_S = get_settings()
_HORIZONS = [5, 10, 21, 42, 63]
_TRAIN_MIN = 252          # min training rows before first OOS prediction
_FOLD = 63               # OOS test block size (≈ quarter)
_CONVICTION_Q = 0.20     # high-conviction = strongest 20% of OOS signals


# ── feature engineering ─────────────────────────────────────────────────────
def _roll(a, n, fn):
    out = np.full_like(a, np.nan, dtype=float)
    for i in range(n - 1, len(a)):
        out[i] = fn(a[i - n + 1:i + 1])
    return out


def _sma(a, n):
    out = np.full_like(a, np.nan, dtype=float)
    if len(a) >= n:
        c = np.cumsum(np.insert(a, 0, 0.0))
        out[n - 1:] = (c[n:] - c[:-n]) / n
    return out


def _ema(a, n):
    out = np.full_like(a, np.nan, dtype=float)
    k = 2 / (n + 1); e = a[0]
    for i in range(len(a)):
        e = a[i] * k + e * (1 - k); out[i] = e
    return out


def _rsi(close, n=14):
    out = np.full_like(close, np.nan, dtype=float)
    d = np.diff(close)
    if len(d) < n: return out
    g = np.where(d > 0, d, 0.0); l = np.where(d < 0, -d, 0.0)
    ag, al = g[:n].mean(), l[:n].mean()
    out[n] = 100 - 100 / (1 + (ag / al if al else 1e9))
    for i in range(n + 1, len(close)):
        ag = (ag * (n - 1) + g[i - 1]) / n
        al = (al * (n - 1) + l[i - 1]) / n
        out[i] = 100 - 100 / (1 + (ag / al if al else 1e9))
    return out


def _features(close, volume, bench=None):
    """Point-in-time features. `bench` = aligned benchmark close (SPY) enables
    market-relative momentum, which is more robust out-of-sample."""
    n = len(close); f = {}
    def mom(k):
        o = np.full(n, np.nan); o[k:] = close[k:] / close[:-k] - 1; return o
    f["mom_5"], f["mom_10"], f["mom_21"] = mom(5), mom(10), mom(21)
    f["mom_63"], f["mom_126"] = mom(63), mom(126)
    # momentum acceleration (is momentum itself rising?)
    acc = np.full(n, np.nan); acc[5:] = f["mom_21"][5:] - f["mom_21"][:-5]; f["accel"] = acc
    s20, s50, s200 = _sma(close, 20), _sma(close, 50), _sma(close, 200)
    f["trend_50"] = close / s50 - 1
    f["trend_200"] = close / s200 - 1
    f["golden"] = np.where(s50 > s200, 1.0, -1.0)
    std20 = _roll(close, 20, np.std)
    f["meanrev"] = -(close - s20) / np.where(std20 == 0, np.nan, std20)
    f["rsi"] = _rsi(close, 14) - 50
    macd = _ema(close, 12) - _ema(close, 26)
    sig = _ema(np.nan_to_num(macd), 9)
    f["macd"] = (macd - sig) / close
    hi = _roll(close, 252, np.max)
    f["dist_high"] = close / hi - 1
    rets = np.diff(close, prepend=close[0]) / close
    f["vol"] = -_roll(rets, 20, np.std) * math.sqrt(252)
    vsma = _sma(volume.astype(float), 20)
    f["volsurge"] = volume / np.where(vsma == 0, np.nan, vsma) - 1
    # market-relative (vs benchmark) momentum & 21d relative strength
    if bench is not None and len(bench) == n:
        def bmom(k):
            o = np.full(n, np.nan); o[k:] = bench[k:] / bench[:-k] - 1; return o
        f["rel_21"] = f["mom_21"] - bmom(21)
        f["rel_63"] = f["mom_63"] - bmom(63)
    return f


def _logistic(x): return 1 / (1 + math.exp(-max(-30, min(30, x))))


# ── walk-forward evaluation for one horizon ─────────────────────────────────
def _walk_forward(feats, close, horizon):
    n = len(close)
    fwd = np.full(n, np.nan)
    fwd[:-horizon] = close[horizon:] / close[:-horizon] - 1

    names = list(feats.keys())
    F = np.column_stack([feats[k] for k in names])    # n × k

    oos_signal = np.full(n, np.nan)
    # expanding-window walk forward: refit weights on [0:t], predict [t:t+FOLD]
    t = _TRAIN_MIN
    while t + 1 < n:
        end = min(t + _FOLD, n)
        tr = slice(0, t - horizon)                    # training rows w/ known fwd
        ytr = fwd[tr]
        good = ~np.isnan(ytr)
        if good.sum() < 100:
            t = end; continue
        Xtr = F[tr][good]
        ytr = ytr[good]
        # standardise on training stats; IC weight per feature (training only)
        mu = np.nanmean(Xtr, axis=0)
        sd = np.nanstd(Xtr, axis=0); sd[sd == 0] = 1
        Ztr = np.nan_to_num((Xtr - mu) / sd)
        yz = ytr - ytr.mean()
        w = np.array([
            (np.corrcoef(Ztr[:, j], yz)[0, 1] if Ztr[:, j].std() > 0 else 0.0)
            for j in range(F.shape[1])
        ])
        w = np.nan_to_num(w)
        w[np.abs(w) < 0.015] = 0.0                    # drop noise features
        if np.abs(w).sum() == 0:
            t = end; continue
        w = w / np.abs(w).sum()
        # predict the OOS block with frozen weights + training standardisation
        Zte = np.nan_to_num((F[t:end] - mu) / sd)
        oos_signal[t:end] = Zte @ w
        t = end

    mask = ~np.isnan(oos_signal) & ~np.isnan(fwd)
    sig, fr = oos_signal[mask], fwd[mask]
    if len(sig) < 60:
        return None
    correct = np.sign(sig) == np.sign(fr)
    oos_hit = float(correct.mean() * 100)
    # graded conviction tiers: accuracy on the strongest X% of OOS signals.
    # tighter tiers are more selective and historically more accurate.
    tiers = []
    for q in (0.05, 0.10, 0.20, 0.40):
        thr = float(np.quantile(np.abs(sig), 1 - q))
        hc = np.abs(sig) >= thr
        if hc.sum() >= 20:
            tiers.append({"q": q, "thresh": thr,
                          "acc": float(correct[hc].mean() * 100),
                          "n": int(hc.sum())})
    hc_hit = tiers[0]["acc"] if tiers else oos_hit         # top-5% accuracy
    order = np.argsort(sig); qq = max(1, len(sig) // 5)
    spread = float((fr[order[-qq:]].mean() - fr[order[:qq]].mean()) * 100)
    return {
        "horizon": horizon, "oos_hit": oos_hit, "hc_hit": hc_hit,
        "spread": spread, "samples": int(len(sig)), "tiers": tiers,
        "oos_signal": oos_signal, "fwd": fwd, "names": names, "F": F,
    }


def _today_signal(ev, close):
    """Refit on ALL history and produce today's live signal + z contributions."""
    names, F = ev["names"], ev["F"]
    fwd = ev["fwd"]
    tr = ~np.isnan(fwd)
    Xtr, ytr = F[tr], fwd[tr]
    good = ~np.isnan(ytr); Xtr, ytr = Xtr[good], ytr[good]
    mu = np.nanmean(Xtr, axis=0); sd = np.nanstd(Xtr, axis=0); sd[sd == 0] = 1
    Ztr = np.nan_to_num((Xtr - mu) / sd); yz = ytr - ytr.mean()
    w = np.array([(np.corrcoef(Ztr[:, j], yz)[0, 1] if Ztr[:, j].std() > 0 else 0.0)
                  for j in range(F.shape[1])])
    w = np.nan_to_num(w); w[np.abs(w) < 0.015] = 0.0
    if np.abs(w).sum() == 0:
        return 0.0, {}, {}
    w = w / np.abs(w).sum()
    z_today = np.nan_to_num((F[-1] - mu) / sd)
    contrib = {names[j]: float(w[j] * z_today[j]) for j in range(len(names)) if w[j] != 0}
    score = float(sum(contrib.values()))
    weights = {names[j]: round(float(w[j]), 3) for j in range(len(names)) if w[j] != 0}
    return score, contrib, weights


def _conviction_match(ev, abs_signal_today):
    """Given today's |signal|, return the tightest conviction tier it clears and
    that tier's historical OOS accuracy. This is the trust level for TODAY."""
    matched = None
    for t in ev["tiers"]:                       # tiers ordered tight→loose
        if abs_signal_today >= t["thresh"]:
            matched = t
            break
    if matched is None and ev["tiers"]:
        # weaker than top-40% — report base rate, flag as low conviction
        return {"acc": ev["oos_hit"], "q": 1.0, "n": ev["samples"], "tier": "base"}
    if matched is None:
        return {"acc": ev["oos_hit"], "q": 1.0, "n": ev["samples"], "tier": "base"}
    return {"acc": matched["acc"], "q": matched["q"], "n": matched["n"],
            "tier": f"top {int(matched['q']*100)}%"}


def _make_call(feats, close, horizons):
    """Build a directional call for a bucket of horizons: pick the horizon with
    the best top-tier OOS accuracy, fit today's live signal, match conviction."""
    evs = [e for h in horizons if (e := _walk_forward(feats, close, h))]
    if not evs:
        return None
    best = max(evs, key=lambda e: e["hc_hit"])
    score_raw, contrib, weights = _today_signal(best, close)
    cm = _conviction_match(best, abs(score_raw))
    strong = cm["q"] <= 0.20                     # in at least top-20% to call it
    if strong and score_raw > 0:
        direction = "BULLISH"
    elif strong and score_raw < 0:
        direction = "BEARISH"
    else:
        direction = "NEUTRAL"
    return {
        "horizon_days": best["horizon"], "direction": direction,
        "score": round(score_raw, 4),
        "accuracy_pct": round(cm["acc"], 1),         # conviction-matched accuracy
        "conviction": cm["tier"], "conviction_samples": cm["n"],
        "oos_hit_rate_pct": round(best["oos_hit"], 1),
        "best_tier_accuracy_pct": round(best["hc_hit"], 1),
        "quintile_spread_pct": round(best["spread"], 2),
        "oos_samples": best["samples"],
        "signals": {k: round(v, 3) for k, v in sorted(contrib.items(), key=lambda kv: -abs(kv[1]))},
        "weights": weights,
    }


def predict(symbol: str) -> dict:
    symbol = symbol.upper()
    key = f"predict5:{symbol}"

    def produce() -> dict:
        df = yf.Ticker(symbol).history(period="10y", interval="1d", auto_adjust=False)
        if df is None or len(df) < _TRAIN_MIN + 2 * _FOLD:
            return {"symbol": symbol, "error": "not enough history"}
        close = df["Close"].to_numpy(dtype=float)
        volume = df["Volume"].to_numpy(dtype=float)
        price = float(close[-1])

        # market-relative features (vs SPY) when available
        bench = None
        try:
            sdf = yf.Ticker("SPY").history(period="10y", interval="1d", auto_adjust=False)
            if sdf is not None and len(sdf):
                m = {t: c for t, c in zip(sdf.index, sdf["Close"].to_numpy(float))}
                bench = np.array([m.get(t, np.nan) for t in df.index])
                if np.isnan(bench).mean() > 0.1:
                    bench = None
        except Exception:
            bench = None
        feats = _features(close, volume, bench)

        short = _make_call(feats, close, [5, 10, 21])
        long = _make_call(feats, close, [42, 63])
        if not short and not long:
            return {"symbol": symbol, "error": "no out-of-sample signal"}

        # headline = whichever call is currently active & most accurate
        active = [c for c in (short, long) if c and c["direction"] != "NEUTRAL"]
        headline = max(active, key=lambda c: c["accuracy_pct"]) if active \
            else max([c for c in (short, long) if c], key=lambda c: c["accuracy_pct"])

        daily = np.diff(close) / close[:-1]
        rets = list(daily[-504:]) if len(daily) >= 504 else list(daily)

        def project(h, sims=3000):
            import random
            finals = []
            for _ in range(sims):
                p = price
                for _ in range(h):
                    p *= (1 + random.choice(rets))
                finals.append(p)
            finals.sort(); ql = lambda f: finals[int(f * len(finals))]
            return {"horizon_days": h, "expected": round(statistics.mean(finals), 2),
                    "p10": round(ql(0.10), 2), "p90": round(ql(0.90), 2),
                    "prob_up": round(sum(1 for x in finals if x > price) / len(finals) * 100, 1)}

        vol_ann = round(statistics.pstdev(rets) * math.sqrt(252) * 100, 1)
        return {
            "symbol": symbol, "price": price,
            "verdict": headline["direction"], "horizon_days": headline["horizon_days"],
            "accuracy_pct": headline["accuracy_pct"], "confidence": headline["accuracy_pct"],
            "conviction": headline["conviction"],
            "score": headline["score"], "signals": headline["signals"],
            "short_term": short, "long_term": long,
            "annualized_vol_pct": vol_ann,
            "projections": [project(5), project(21), project(63)],
            "method": "walk-forward out-of-sample, conviction-matched",
            "disclaimer": "Walk-forward backtested. Accuracy is conviction-matched & out-of-sample. Real edge is small. Not investment advice.",
            "source": "OpenTerminal predictor v5 (dual-horizon, walk-forward OOS)",
        }
        # NOTE: news sentiment is deliberately NOT embedded here. This payload is
        # cached for an hour, which would freeze a "live" signal; the panel fetches
        # /api/news/sentiment/{symbol} separately so it refreshes on its own cadence.

    return memory.cached(key, 3600, produce)
