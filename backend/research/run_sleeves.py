"""Can sleeve DIVERSIFICATION push the honest Sharpe toward 2.0?

A single long-biased US-equity momentum book tops out ~1.1 Sharpe OOS (proven, and
trend/vol overlays cut drawdown far more than they lift Sharpe). The ONLY honest
lever left is combining genuinely low-correlation return streams: the Sharpe of a
risk-parity blend of N uncorrelated sleeves scales ~√N. So the question is purely
empirical — do these sleeves actually decorrelate, and what does the blend's
*daily-return* Sharpe come out to?

Sleeves (each a full daily-return series on the same calendar, costs included):
  A  long-biased risk-managed equity book  (the current shippable engine)
  B  market-neutral cross-sectional long-short (top-vs-bottom quintile, dollar-
     neutral) on the linear+neutral signal — beta-stripped, should decorrelate from A
  C  defensive dual-momentum trend sleeve (TLT/IEF/GLD/DBC/… absolute-momentum gated)

We measure each sleeve's standalone daily Sharpe, the full correlation matrix, then
an inverse-vol (risk-parity) blend and the ex-post mean-variance (max-Sharpe) blend
as an UPPER BOUND. Everything on the real daily curve — no downsampled-curve fake
Sharpe. Honest verdict printed at the end.
"""
import numpy as np
import pandas as pd

from app.providers.universe import load_panel, load_defensive, load_sectors, load_trend
from app.providers import portfolio_engine as pe
from app.providers import xsection
from app.providers import validation

np.seterr(all="ignore")
TD = 252
H = 42


def dstats(r: pd.Series) -> dict:
    r = r.dropna()
    mu, sd = r.mean(), r.std()
    sharpe = mu / sd * np.sqrt(TD) if sd else 0.0
    dn = r[r < 0].std()
    sortino = mu / dn * np.sqrt(TD) if dn else 0.0
    eq = (1 + r).cumprod()
    mdd = float(((np.maximum.accumulate(eq) - eq) / np.maximum.accumulate(eq)).max())
    yrs = len(r) / TD
    cagr = eq.iloc[-1] ** (1 / yrs) - 1
    return {"sharpe": round(sharpe, 2), "sortino": round(sortino, 2),
            "cagr_pct": round(cagr * 100, 1), "vol_pct": round(sd * np.sqrt(TD) * 100, 1),
            "mdd_pct": round(mdd * 100, 1), "calmar": round(cagr / mdd, 2) if mdd else 0.0}


def line(name, r):
    s = dstats(r)
    print(f"  {name:<30} Sharpe {s['sharpe']:>5}  Sortino {s['sortino']:>5}  "
          f"CAGR {s['cagr_pct']:>5}%  Vol {s['vol_pct']:>5}%  MaxDD {s['mdd_pct']:>5}%  "
          f"Calmar {s['calmar']:>5}")


def market_neutral_sleeve(close, volume, score, horizon=H, cost_bps=5.0,
                          top_q=0.2, vol_lookback=60):
    """Daily-compounded dollar-neutral long-short: +inv-vol top quintile,
    -inv-vol bottom quintile, rebalanced every `horizon` days. Beta-neutral by
    construction (long and short both drawn from the same neutralised score)."""
    rets = close.pct_change().fillna(0.0)
    dates = score.index
    cost = cost_bps / 10000.0
    start = 504
    cd, v = [dates[start]], [1.0]
    prev = {}
    i = start
    while i < len(dates) - 1:
        s = score.iloc[i].dropna()
        if len(s) < 20:
            i += horizon; continue
        q = s.rank(pct=True)
        longs = list(s[q >= 1 - top_q].index)
        shorts = list(s[q <= top_q].index)
        def invw(bk, sign):
            win = rets.iloc[max(0, i - vol_lookback):i][bk]
            inv = (1.0 / win.std().replace(0, np.nan)).replace([np.inf, -np.inf], np.nan).dropna()
            if inv.empty or inv.sum() == 0:
                return {tk: sign / len(bk) for tk in bk}
            w = inv / inv.sum()
            return {tk: sign * float(w.get(tk, 0.0)) for tk in bk}
        w = {**invw(longs, +1.0), **invw(shorts, -1.0)}   # gross 2.0, net 0
        end = min(i + horizon, len(dates) - 1)
        for j in range(i + 1, end + 1):
            dj = dates[j]
            g = float(sum(w.get(tk, 0.0) * rets.loc[dj, tk] for tk in w))
            keys = set(w) | set(prev)
            turn = sum(abs(w.get(k, 0.0) - prev.get(k, 0.0)) for k in keys)
            c = turn * cost if j == i + 1 else 0.0          # cost only at rebalance
            v.append(v[-1] * (1 + g - c)); cd.append(dj)
        prev = w
        i = end
    return pd.Series(np.diff(v) / np.array(v[:-1]), index=cd[1:])


def reversal_score(close, volume, lb=5):
    """Cross-sectional short-term reversal signal, sector/beta-neutralised: rank by
    the NEGATIVE of the trailing `lb`-day return (buy losers, sell winners). Known
    to be structurally NEGATIVELY correlated with momentum → a real decorrelator.
    Neutralised so it isn't just a low-beta / sector tilt."""
    feats = xsection.feature_panel(close, volume)
    raw = -close.pct_change(lb)
    z = xsection._zscore_rows(raw)
    return xsection.neutralize(z, beta=feats["beta_60"], sector_map=load_sectors())


def tsmom_sleeve(tclose, cost_bps=5.0, vol_lb=60, target_vol=0.10,
                 lookbacks=(21, 63, 252), rebal=21):
    """Time-series-momentum / managed-futures trend sleeve (Moskowitz-Ooi-Pedersen).
    For each cross-asset instrument, take the sign of a multi-horizon trailing
    return (long uptrends, SHORT downtrends), size each position by inverse vol so
    every instrument contributes equal risk, then scale the whole book to a constant
    `target_vol`. Rebalanced every `rebal` days. Genuinely uncorrelated to the equity
    cross-section and positive in crashes ('crisis alpha'). All causal; costs on
    turnover. Returns the daily-return series."""
    rets = tclose.pct_change().fillna(0.0)
    dates = tclose.index
    cost = cost_bps / 10000.0
    tv_daily = target_vol / np.sqrt(TD)
    start = 260
    cd, v = [dates[start]], [1.0]
    prev: dict[str, float] = {}
    book_hist: list[float] = []
    i = start
    while i < len(dates) - 1:
        cols = [c for c in tclose.columns if not np.isnan(tclose[c].iloc[i])]
        # multi-horizon trend sign, averaged → in [-1,1]
        sig = {}
        for c in cols:
            votes = []
            for lb in lookbacks:
                if i - lb >= 0 and tclose[c].iloc[i - lb] > 0:
                    votes.append(np.sign(tclose[c].iloc[i] / tclose[c].iloc[i - lb] - 1))
            if votes:
                sig[c] = float(np.mean(votes))
        # inverse-vol risk weights (causal)
        win = rets.iloc[max(0, i - vol_lb):i]
        iv = {c: 1.0 / win[c].std() for c in sig if win[c].std() > 0}
        tot = sum(abs(sig[c]) * iv[c] for c in iv) or 1.0
        w = {c: sig[c] * iv[c] / tot for c in iv}              # risk-parity, signed
        end = min(i + rebal, len(dates) - 1)
        for j in range(i + 1, end + 1):
            dj = dates[j]
            gross = float(sum(w.get(c, 0.0) * rets.loc[dj, c] for c in w))
            # scale to target vol from trailing realised book vol (causal)
            expo = 1.0
            if len(book_hist) > vol_lb:
                rv = float(np.std(book_hist[-vol_lb:]))
                if rv > 0:
                    expo = min(2.0, tv_daily / rv)
            book_hist.append(gross)
            scaled = {c: expo * w.get(c, 0.0) for c in w}
            turn = sum(abs(scaled.get(c, 0.0) - prev.get(c, 0.0))
                       for c in set(scaled) | set(prev)) if j == i + 1 else 0.0
            v.append(v[-1] * (1 + expo * gross - turn * cost)); cd.append(dj)
            prev = scaled
        i = end
    return pd.Series(np.diff(v) / np.array(v[:-1]), index=cd[1:])


def defensive_sleeve(dclose, horizon=H, cost_bps=5.0, mom_lb=126, vol_lb=60):
    """Dual-momentum defensive book: hold the inverse-vol mix of defensive assets
    whose trailing momentum is positive; else cash. Fully-invested daily curve."""
    drets = dclose.pct_change().fillna(0.0)
    cost = cost_bps / 10000.0
    dates = dclose.index
    start = max(252, mom_lb + 5)
    cd, v = [dates[start]], [1.0]
    prev = {}
    for k in range(start + 1, len(dates)):
        d_prev = dates[k - 1]
        w = pe._defensive_alloc(dclose, drets, d_prev, mom_lb=mom_lb, vol_lb=vol_lb)
        g = float(sum(w.get(a, 0.0) * drets.loc[dates[k], a] for a in w))
        turn = sum(abs(w.get(a, 0.0) - prev.get(a, 0.0)) for a in set(w) | set(prev))
        v.append(v[-1] * (1 + g - turn * cost)); cd.append(dates[k])
        prev = w
    return pd.Series(np.diff(v) / np.array(v[:-1]), index=cd[1:])


def blend_invvol(sleeves: dict[str, pd.Series], lookback=120, target_vol=0.10,
                 vol_target=True, max_lev=1.5):
    """Causal risk-parity blend: each day weight sleeve i by 1/its trailing vol
    (inverse-vol = risk parity). If `vol_target`, additionally scale the whole
    book to `target_vol` (capped at `max_lev`). All weights use returns through
    t-1 only (rolling+shift(1)). Returns the blended daily series."""
    df = pd.DataFrame(sleeves).dropna()
    rv = df.rolling(lookback).std().shift(1)             # trailing vol, lagged
    iv = 1.0 / rv
    w = iv.div(iv.sum(axis=1), axis=0)
    raw = (w * df).sum(axis=1)
    if not vol_target:
        return raw.dropna()
    # scale to target vol using trailing blended vol (causal)
    bvol = raw.rolling(lookback).std().shift(1) * np.sqrt(TD)
    expo = (target_vol / bvol).clip(upper=max_lev).fillna(1.0)
    return (raw * expo).dropna()


def main():
    close, volume = load_panel("10y")
    dclose, _ = load_defensive("10y")
    print(f"universe {close.shape[1]} names  {close.index[0].date()}→{close.index[-1].date()}\n")

    score = pe.build_score(close, volume, horizon=H, neutralize=True)

    # ---- sleeve A: current risk-managed long-biased engine ----
    A = pe.backtest(close, volume, score, horizon=H, target_vol=0.09,
                    max_leverage=1.5, inv_vol=True, vol_target=True, regime=True,
                    market_hedge=0.5, rf_annual=0.02, vol_halflife=60,
                    def_close=dclose, def_mom_lb=252)["daily_returns"].dropna()
    # ---- sleeve B: market-neutral long-short ----
    B = market_neutral_sleeve(close, volume, score, horizon=H)
    # ---- sleeve C: defensive dual-momentum ----
    C = defensive_sleeve(dclose, horizon=H)

    # ---- sleeve E: cross-asset time-series-momentum (managed futures) ----
    tclose = load_trend("10y").reindex(close.index).ffill()
    E = tsmom_sleeve(tclose)
    E10 = tsmom_sleeve(tclose, cost_bps=10.0)

    print("── standalone sleeves (honest daily-return stats, costs in) ──")
    line("A  long-biased risk-managed", A)
    line("B  market-neutral long-short", B)
    line("C  defensive dual-momentum", C)
    line("E  cross-asset TSMOM (5bps)", E)
    line("E  cross-asset TSMOM (10bps)", E10)

    sleeves = {"A_long": A, "B_mktneutral": B, "C_defensive": C, "E_tsmom": E}
    df = pd.DataFrame(sleeves).dropna()
    print(f"\n── sleeve correlation matrix ({len(df)} common days) ──")
    print(df.corr().round(2).to_string().replace("\n", "\n  ").rjust(0))

    print("\n── decompose: pure diversification vs +vol-target overlay ──")
    static = blend_invvol(sleeves, vol_target=False)
    line("static risk-parity (no tv)", static)
    print("   (theoretical uncorrelated ceiling sqrt(ΣSharpe²) = "
          f"{np.sqrt(sum(dstats(s)['sharpe']**2 for s in sleeves.values())):.2f})")
    print("\n── + vol-target overlay (max_lev 1.5, the Moreira-Muir vol-managed lift) ──")
    for tv in (0.08, 0.10, 0.12):
        bl = blend_invvol(sleeves, target_vol=tv)
        line(f"risk-parity blend tv={tv:.0%}", bl)

    # A+B only (drop defensive if it drags), and pairwise
    for combo in (["A_long", "B_mktneutral"], ["A_long", "C_defensive"],
                  ["B_mktneutral", "C_defensive"]):
        bl = blend_invvol({k: sleeves[k] for k in combo}, target_vol=0.10)
        line("blend " + "+".join(c.split("_")[0] for c in combo), bl)

    # ---- ex-post max-Sharpe (mean-variance) blend = UPPER BOUND (in-sample!) ----
    mu = df.mean().to_numpy()
    cov = df.cov().to_numpy()
    wlong = np.linalg.solve(cov, mu)
    wlong = np.clip(wlong, 0, None)                       # long-only sleeve weights
    wlong = wlong / wlong.sum()
    mv = (df * wlong).sum(axis=1)
    print("\n── ex-post max-Sharpe blend (IN-SAMPLE upper bound, not tradable) ──")
    print(f"  sleeve weights: " + ", ".join(f"{c}={w:.2f}" for c, w in zip(df.columns, wlong)))
    line("max-Sharpe blend (scaled 10%)", mv / mv.std() * (0.10 / np.sqrt(TD)))

    # ---- deflated Sharpe on the honest STATIC blend (the defensible win) ----
    for label, series, nt in (("static risk-parity (no lev)", static, 40),
                              ("vol-targeted tv=8% lev1.5", blend_invvol(sleeves, target_vol=0.08), 80)):
        dsr = validation.deflated_sharpe(series.to_numpy(), n_trials=nt, periods_per_year=TD)
        print(f"\n  Deflated Sharpe — {label} (n_trials={nt}): DSR={dsr['dsr']}  "
              f"Sharpe_ann={dsr['sharpe_ann']}  {'✓' if dsr['significant'] else '✗ not'} significant")

    # ---- robustness: does each sleeve survive a split-half (first vs second 5y)? ----
    print("\n── split-half robustness (does the blend hold in both halves?) ──")
    bl = static
    half = len(bl) // 2
    for label, seg in (("first half ", bl.iloc[:half]), ("second half", bl.iloc[half:])):
        line(label, seg)


if __name__ == "__main__":
    main()
