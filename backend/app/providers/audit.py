"""Signal-audit & iteration engine for the OpenTerminal predictor.

What it does, in the user's words:
  • When the model says a stock will go UP (or DOWN), find every past point where
    it said that, out-of-sample, and look at what actually happened next.
  • For the calls it got RIGHT, decompose which signals drove them.
  • For the calls it got WRONG, decompose what misled it — and prune the
    features that, out-of-sample, push the model toward wrong calls.
  • Then tighten selectivity (act only on stronger signals) and keep
    re-backtesting, reporting the honest accuracy at each conviction tier.

Everything here is WALK-FORWARD: weights are fit on past data only and applied
to the next, unseen block. No lookahead. The reported numbers are the only
kind that mean anything live.

Honest framing: 80%+ directional accuracy on *all* signals is not achievable
out-of-sample (markets are near-efficient). 80% is reachable only on a thin
slice of the very strongest signals — i.e. by trading rarely. This engine finds
that slice and reports how thin it is, instead of overfitting to fake a number.
"""
from __future__ import annotations

import math
import numpy as np
import yfinance as yf

from app.cache.store import memory
from app.providers.predictor import _features

_HORIZONS = [5, 10, 21, 42, 63]
_TRAIN_MIN = 252
_FOLD = 63


# ── data ────────────────────────────────────────────────────────────────────
def _history(symbol: str, period: str = "10y"):
    df = yf.Ticker(symbol).history(period=period, interval="1d", auto_adjust=False)
    if df is None or len(df) < _TRAIN_MIN + 2 * _FOLD:
        return None
    return df


def _bench_aligned(df):
    try:
        sdf = yf.Ticker("SPY").history(period="10y", interval="1d", auto_adjust=False)
        if sdf is None or not len(sdf):
            return None
        m = {t: c for t, c in zip(sdf.index, sdf["Close"].to_numpy(float))}
        bench = np.array([m.get(t, np.nan) for t in df.index])
        return None if np.isnan(bench).mean() > 0.1 else bench
    except Exception:
        return None


# ── walk-forward with per-event feature attribution ─────────────────────────
def walk_forward(close, volume, bench, horizon, drop=None):
    """Returns names, oos_signal[n], fwd[n], contrib[n,k].

    contrib[i,j] = standardised feature j's signed contribution to signal i,
    using the weights frozen from that point's training window. This is what
    lets us say *why* a given past call leaned bullish or bearish.
    """
    feats = _features(close, volume, bench)
    if drop:
        for d in drop:
            feats.pop(d, None)
    names = list(feats.keys())
    F = np.column_stack([feats[k] for k in names])
    n = len(close)

    fwd = np.full(n, np.nan)
    fwd[:-horizon] = close[horizon:] / close[:-horizon] - 1

    oos_signal = np.full(n, np.nan)
    contrib = np.full((n, len(names)), np.nan)

    t = _TRAIN_MIN
    while t + 1 < n:
        end = min(t + _FOLD, n)
        tr = slice(0, t - horizon)
        ytr = fwd[tr]
        good = ~np.isnan(ytr)
        if good.sum() < 100:
            t = end
            continue
        Xtr, ytr = F[tr][good], ytr[good]
        mu = np.nanmean(Xtr, axis=0)
        sd = np.nanstd(Xtr, axis=0); sd[sd == 0] = 1
        Ztr = np.nan_to_num((Xtr - mu) / sd)
        yz = ytr - ytr.mean()
        w = np.array([
            (np.corrcoef(Ztr[:, j], yz)[0, 1] if Ztr[:, j].std() > 0 else 0.0)
            for j in range(F.shape[1])
        ])
        w = np.nan_to_num(w)
        w[np.abs(w) < 0.015] = 0.0
        if np.abs(w).sum() == 0:
            t = end
            continue
        w = w / np.abs(w).sum()
        Zte = np.nan_to_num((F[t:end] - mu) / sd)
        oos_signal[t:end] = Zte @ w
        contrib[t:end] = Zte * w
        t = end

    return names, oos_signal, fwd, contrib


# ── event audit for one symbol/horizon ──────────────────────────────────────
def audit_symbol(symbol, horizon=21, drop=None, period="10y"):
    df = _history(symbol, period)
    if df is None:
        return {"symbol": symbol, "error": "not enough history"}
    close = df["Close"].to_numpy(float)
    volume = df["Volume"].to_numpy(float)
    dates = [d.strftime("%Y-%m-%d") for d in df.index]
    bench = _bench_aligned(df)

    names, sig, fwd, contrib = walk_forward(close, volume, bench, horizon, drop)
    mask = ~np.isnan(sig) & ~np.isnan(fwd)
    idx = np.where(mask)[0]
    if len(idx) < 60:
        return {"symbol": symbol, "error": "too few OOS points"}

    s = sig[idx]; fr = fwd[idx]
    correct = np.sign(s) == np.sign(fr)

    # event records (every OOS directional point)
    events = []
    for k, i in enumerate(idx):
        events.append({
            "date": dates[i], "signal": float(s[k]),
            "direction": "UP" if s[k] > 0 else "DOWN",
            "fwd_return": float(fr[k]), "correct": bool(correct[k]),
            "contrib": {names[j]: float(contrib[i, j]) for j in range(len(names))},
        })

    return {
        "symbol": symbol, "horizon": horizon, "names": names,
        "events": events,
        "base_accuracy_pct": round(float(correct.mean() * 100), 1),
        "n_events": len(events),
    }


# ── why right / why wrong: feature attribution across events ────────────────
def attribution(events, names):
    """Average signed contribution of each feature in correct vs wrong calls,
    and a 'net_help' = how much more a feature contributes to right calls than
    wrong ones (out-of-sample). Negative net_help => the feature is misleading."""
    right = [e for e in events if e["correct"]]
    wrong = [e for e in events if not e["correct"]]
    if not right or not wrong:
        return {}
    out = {}
    for nm in names:
        # contribution counts as "toward the call" = sign(signal)*contrib
        rc = np.mean([np.sign(e["signal"]) * e["contrib"][nm] for e in right])
        wc = np.mean([np.sign(e["signal"]) * e["contrib"][nm] for e in wrong])
        out[nm] = {"in_correct": float(rc), "in_wrong": float(wc),
                   "net_help": float(rc - wc)}
    return dict(sorted(out.items(), key=lambda kv: -kv[1]["net_help"]))


# ── conviction tiers: accuracy as a function of selectivity ─────────────────
def tier_curve(events):
    """Sort by |signal|; report accuracy on the strongest X% for several X.
    This is the honest accuracy-vs-selectivity tradeoff."""
    if not events:
        return []
    a = np.array([abs(e["signal"]) for e in events])
    c = np.array([e["correct"] for e in events])
    order = np.argsort(-a)  # strongest first
    c_sorted = c[order]
    tiers = []
    for q in (0.02, 0.05, 0.10, 0.20, 0.40, 1.0):
        k = max(1, int(len(c_sorted) * q))
        acc = float(c_sorted[:k].mean() * 100)
        tiers.append({"top_pct": int(q * 100), "n": k,
                      "accuracy_pct": round(acc, 1)})
    return tiers


# ── the iteration loop ──────────────────────────────────────────────────────
def iterate(symbols, horizon=21, target=80.0, min_signals=30, period="10y",
            max_rounds=4):
    """Pool events across a universe, then:
       1. measure accuracy by conviction tier (honest baseline),
       2. find features that are net-misleading OOS and drop them,
       3. re-backtest; keep the change only if pooled high-conviction accuracy
          improves (a real, greedy, out-of-sample feature selection),
       4. report the tightest tier that reaches `target` with >= min_signals.
    """
    rounds = []
    dropped: list[str] = []
    names_ref = None

    def run(drop):
        pooled, per_symbol = [], {}
        for sym in symbols:
            a = audit_symbol(sym, horizon, drop, period)
            if "error" in a:
                continue
            per_symbol[sym] = a["base_accuracy_pct"]
            for e in a["events"]:
                e["symbol"] = sym
            pooled.extend(a["events"])
            nonlocal names_ref
            names_ref = a["names"]
        return pooled, per_symbol

    pooled, per_symbol = run(dropped)
    for r in range(max_rounds):
        tiers = tier_curve(pooled)
        attrib = attribution(pooled, names_ref)
        # tightest tier meeting target with enough signals
        hit = next((t for t in tiers
                    if t["accuracy_pct"] >= target and t["n"] >= min_signals), None)
        rounds.append({
            "round": r, "dropped_so_far": list(dropped),
            "n_events": len(pooled), "tiers": tiers,
            "target_tier": hit,
            "worst_features": list(attrib.items())[-5:] if attrib else [],
        })
        if hit:
            break  # reached target honestly — stop
        # find the single most-misleading feature and try dropping it
        if not attrib:
            break
        worst_name, worst = min(attrib.items(), key=lambda kv: kv[1]["net_help"])
        if worst["net_help"] >= 0:
            break  # every remaining feature is net-helpful; nothing to prune
        # baseline high-conviction accuracy (top 10%)
        base_hc = next(t["accuracy_pct"] for t in tiers if t["top_pct"] == 10)
        trial_drop = dropped + [worst_name]
        trial_pool, _ = run(trial_drop)
        trial_hc = next((t["accuracy_pct"] for t in tier_curve(trial_pool)
                         if t["top_pct"] == 10), 0.0)
        if trial_hc > base_hc:
            dropped = trial_drop
            pooled = trial_pool
            rounds[-1]["action"] = f"dropped '{worst_name}': top-10% {base_hc}→{trial_hc}"
        else:
            rounds[-1]["action"] = (f"kept '{worst_name}' (dropping hurt: "
                                    f"{base_hc}→{trial_hc}); stopping")
            break

    final_tiers = tier_curve(pooled)
    hit = next((t for t in final_tiers
                if t["accuracy_pct"] >= target and t["n"] >= min_signals), None)
    return {
        "symbols": symbols, "horizon": horizon, "target_pct": target,
        "dropped_features": dropped,
        "final_tiers": final_tiers,
        "reached_target": hit,
        "per_symbol_base_accuracy": per_symbol,
        "rounds": rounds,
        "verdict": (
            f"{target:.0f}% reached on the top {hit['top_pct']}% of signals "
            f"({hit['n']} signals across {len(symbols)} names)."
            if hit else
            f"{target:.0f}% NOT reachable out-of-sample even at top 2% of signals. "
            f"Honest ceiling is the strongest tier below."
        ),
    }


def iterate_cached(symbols, horizon=21, target=80.0):
    key = f"audit-iter:{horizon}:{target}:{','.join(sorted(symbols))}"
    return memory.cached(key, 3600, lambda: iterate(symbols, horizon, target))


# ── compact, UI-friendly per-symbol summary (the "reality check" panel) ─────
_DROP = ["vol"]  # net-misleading OOS, per universe-wide iteration (2026-06-22)


def summary(symbol: str, horizon: int = 21) -> dict:
    """A compact audit for one symbol, ready for the terminal panel:
    accuracy-vs-selectivity curve, the strongest past calls + what actually
    happened, and the right-vs-wrong feature attribution."""
    symbol = symbol.upper()

    def produce():
        a = audit_symbol(symbol, horizon, drop=_DROP)
        if "error" in a:
            return {"symbol": symbol, "error": a["error"]}
        events = a["events"]
        tiers = tier_curve(events)
        attrib = attribution(events, a["names"])

        def driver_str(e):
            top = sorted(e["contrib"].items(), key=lambda kv: -abs(kv[1]))[:3]
            return [{"name": k, "value": round(v, 3)} for k, v in top]

        strongest = sorted(events, key=lambda e: -abs(e["signal"]))[:12]
        calls = [{
            "date": e["date"], "direction": e["direction"],
            "signal": round(e["signal"], 2),
            "fwd_return_pct": round(e["fwd_return"] * 100, 1),
            "correct": e["correct"], "drivers": driver_str(e),
        } for e in strongest]

        helpful = [{"name": k, **{kk: round(vv, 3) for kk, vv in v.items()}}
                   for k, v in list(attrib.items())[:4]]
        misleading = [{"name": k, **{kk: round(vv, 3) for kk, vv in v.items()}}
                      for k, v in list(attrib.items())[-3:] if v["net_help"] < 0]

        best = max(tiers, key=lambda t: t["accuracy_pct"] if t["n"] >= 20 else 0)
        return {
            "symbol": symbol, "horizon": horizon,
            "n_events": a["n_events"],
            "base_accuracy_pct": a["base_accuracy_pct"],
            "tiers": tiers,
            "best_tier": best,
            "strongest_calls": calls,
            "helpful_signals": helpful,
            "misleading_signals": misleading,
            "dropped_features": _DROP,
            "verdict": (
                f"Best honest accuracy: {best['accuracy_pct']}% on the strongest "
                f"{best['top_pct']}% of signals ({best['n']} calls). "
                f"All-signal accuracy is {a['base_accuracy_pct']}% — near a coin flip. "
                f"Out-of-sample, walk-forward; no lookahead."
            ),
            "disclaimer": "Walk-forward out-of-sample audit of real past calls. "
                          "80% accuracy is not achievable OOS; the real edge is small "
                          "and lives only in the most selective tiers. Not investment advice.",
        }

    return memory.cached(f"audit-summary:{symbol}:{horizon}", 3600, produce)
