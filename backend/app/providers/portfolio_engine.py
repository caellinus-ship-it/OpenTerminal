"""Risk-managed portfolio construction on top of the cross-sectional signal.

The cross-sectional score (linear composite or GBT) decides *which* stocks to own.
This module decides *how much* — and that's where the Sharpe / drawdown win comes
from. Three standard, decades-old, NON-curve-fit levers, stacked:

  1. Inverse-volatility weighting inside the basket (risk parity, not equal $) —
     stops one wild name from dominating portfolio risk.
  2. A trend / regime overlay (SPY vs its 200-day moving average, à la Faber 2007) —
     scales gross exposure down when the broad market is in a downtrend. This is
     what actually dodges 2018-Q4 / 2020 / 2022 drawdowns.
  3. Volatility targeting (AQR-style) — scale exposure so the book runs at a
     constant target vol; de-levers into turbulence, re-levers into calm.

Everything is point-in-time: exposure on day t uses only information available at
t-1 (trailing vols, yesterday's SPY/MA). Daily compounding → honest Sharpe and a
true daily max-drawdown. Costs charged on both basket turnover and exposure changes.

`backtest()` returns the strategy curve, SPY, and an equal-weight-no-overlay
baseline so the improvement is always shown head-to-head.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.providers import xsection

TRADING_DAYS = 252


def _inv_vol_weights(basket: list[str], rets: pd.DataFrame, day_idx: int,
                     lookback: int = 60) -> dict[str, float]:
    """Inverse-vol weights for `basket` using trailing `lookback` daily returns
    ending the day BEFORE entry (causal). Falls back to equal weight if degenerate."""
    win = rets.iloc[max(0, day_idx - lookback):day_idx][basket]
    sd = win.std()
    inv = 1.0 / sd.replace(0, np.nan)
    inv = inv.replace([np.inf, -np.inf], np.nan).dropna()
    if inv.empty or inv.sum() == 0:
        return {tk: 1.0 / len(basket) for tk in basket}
    w = (inv / inv.sum()).to_dict()
    # any name without a vol estimate gets dropped → renormalise
    return w


def _regime_scale(spy: pd.Series, floor: float = 0.0, ma: int = 200,
                  band: float = 0.05) -> pd.Series:
    """Smooth trend overlay in [floor, 1]: full exposure when SPY is `band` above
    its `ma`-day MA, linearly cut to `floor` when it's `band` below. Smooth (not a
    binary switch) so a single whipsaw day doesn't flip the whole book."""
    ratio = spy / spy.rolling(ma).mean() - 1.0          # % above/below the MA
    scale = (ratio + band) / (2 * band)                  # -band→0, +band→1
    return scale.clip(floor, 1.0)


def _defensive_alloc(def_close: pd.DataFrame, def_rets: pd.DataFrame, day,
                     mom_lb: int = 126, vol_lb: int = 60, rf_daily: float = 0.0
                     ) -> dict[str, float]:
    """Dual-momentum defensive allocation as of `day` (causal): among the
    defensive assets whose trailing `mom_lb`-day return is positive (absolute-
    momentum gate), allocate inverse-vol; if none qualify, sit in cash (0%/rf).
    Returns weights that sum to ≤1; the shortfall is implicit cash."""
    if day not in def_close.index:
        return {}
    loc = def_close.index.get_loc(day)
    if loc < mom_lb:
        return {}
    px = def_close.iloc[loc]
    mom = px / def_close.iloc[loc - mom_lb] - 1.0
    win = def_rets.iloc[max(0, loc - vol_lb):loc]
    sd = win.std()
    cands = [a for a in def_close.columns
             if mom.get(a, -1) > 0 and sd.get(a, 0) > 0 and np.isfinite(sd.get(a, np.nan))]
    if not cands:
        return {}
    inv = {a: 1.0 / sd[a] for a in cands}
    tot = sum(inv.values())
    return {a: inv[a] / tot for a in cands}


def backtest(close: pd.DataFrame, volume: pd.DataFrame, score: pd.DataFrame,
             horizon: int = 42, top_q: float = 0.2, cost_bps: float = 5.0,
             vol_lookback: int = 60, target_vol: float = 0.10,
             max_leverage: float = 1.0, regime_floor: float = 0.0,
             regime_ma: int = 200, inv_vol: bool = True,
             vol_target: bool = True, regime: bool = True,
             market_hedge: float = 0.0, beta_lookback: int = 60,
             rf_annual: float = 0.0, def_close: pd.DataFrame | None = None,
             def_mom_lb: int = 126, vol_halflife: int = 60,
             expo_band: float = 0.0, start: int = 504) -> dict:
    """Daily-compounded long-only book driven by `score`.

    Rebalance the *basket* every `horizon` days (top-quintile of the score), but
    re-solve *exposure* every day from the trailing realised vol of the held book
    and the SPY trend overlay. `max_leverage` caps gross exposure (1.0 = never
    borrow; the overlay can only de-risk).

    `market_hedge` (0→1) shorts that fraction of the book's trailing beta in SPY
    each day, stripping market exposure so the residual is closer to pure alpha —
    the main lever that lifts Sharpe (not just drawdown). `rf_annual` pays a
    risk-free yield on the un-invested fraction of capital (idle cash earns
    T-bills), which raises Sharpe in risk-off periods at zero added risk."""
    rets = close.pct_change().fillna(0.0)
    dates = score.index
    cost = cost_bps / 10000.0
    spy = close["SPY"] if "SPY" in close else close.mean(axis=1)
    spy_ret = spy.pct_change().fillna(0.0)

    reg = (_regime_scale(spy, floor=regime_floor, ma=regime_ma)
           if regime else pd.Series(1.0, index=dates))
    tv_daily = target_vol / np.sqrt(TRADING_DAYS)
    rf_daily = rf_annual / TRADING_DAYS
    def_rets = (def_close.pct_change().fillna(0.0)
                if def_close is not None else None)
    prev_def: dict[str, float] = {}

    cd = [dates[start]]
    v_strat, v_base, v_spy = [1.0], [1.0], [1.0]
    prev_w: dict[str, float] = {}
    prev_hedge = 0.0
    held_expo: float | None = None             # current (deadbanded) exposure
    basket_rets_hist: list[float] = []         # realised gross-basket daily returns

    i = start
    while i < len(dates) - 1:
        s = score.iloc[i].dropna()
        if len(s) < 20:
            i += horizon
            continue
        q = s.rank(pct=True)
        basket = list(s[q >= 1 - top_q].index)
        w = (_inv_vol_weights(basket, rets, i, vol_lookback) if inv_vol
             else {tk: 1.0 / len(basket) for tk in basket})
        end = min(i + horizon, len(dates) - 1)
        for j in range(i + 1, end + 1):
            dj = dates[j]
            # gross (fully-invested) basket return for the day
            gross = float(sum(w.get(tk, 0.0) * rets.loc[dj, tk] for tk in basket))
            # NOTE: exposure/hedge for day j are sized from history THROUGH j-1
            # only (basket_rets_hist excludes today's gross until appended below) —
            # no lookahead into the return being sized.
            # exposure from trailing realised vol of the gross book (causal) …
            expo = max_leverage
            if vol_target and len(basket_rets_hist) > vol_lookback:
                if vol_halflife > 0:                     # EWMA vol — more responsive
                    rv = float(pd.Series(basket_rets_hist).ewm(
                        halflife=vol_halflife).std().iloc[-1])
                else:
                    rv = float(np.std(basket_rets_hist[-vol_lookback:]))
                if rv > 0:
                    expo = min(max_leverage, tv_daily / rv)
            # … times the regime overlay (uses yesterday's SPY/MA)
            expo *= float(reg.iloc[j - 1]) if not np.isnan(reg.iloc[j - 1]) else max_leverage
            # exposure deadband: don't retrade unless the target moved enough —
            # cuts the daily micro-rebalancing turnover that eats net return
            if expo_band > 0 and held_expo is not None:
                if abs(expo - held_expo) <= expo_band * max(held_expo, 1e-6):
                    expo = held_expo
            held_expo = expo
            # trailing beta of the gross book vs SPY → short `market_hedge`×beta
            hedge = 0.0
            if market_hedge > 0 and len(basket_rets_hist) > beta_lookback:
                b = np.array(basket_rets_hist[-beta_lookback:])
                m = spy_ret.iloc[j - beta_lookback:j].to_numpy()
                # np.cov defaults to ddof=1 (sample); match it here so cov/var
                # don't use mismatched denominators (that silently inflated the
                # hedge beta by N/(N-1), ~1.7% over-hedged at beta_lookback=60).
                vm = m.var(ddof=1)
                beta = (np.cov(b, m)[0, 1] / vm) if vm > 0 else 1.0
                hedge = market_hedge * float(np.clip(beta, 0.0, 2.5)) * expo
            basket_rets_hist.append(gross)               # now record today's return
            # turnover cost: change in per-name dollar exposure + hedge since yesterday
            cur = {tk: expo * w.get(tk, 0.0) for tk in basket}
            keys = set(cur) | set(prev_w)
            turn = (sum(abs(cur.get(k, 0.0) - prev_w.get(k, 0.0)) for k in keys)
                    + abs(hedge - prev_hedge))
            spy_today = float(spy_ret.iloc[j])
            idle = max(0.0, 1.0 - expo)                  # un-invested capital
            # route idle capital into the dual-momentum defensive sleeve (else cash)
            def_pnl = idle * rf_daily
            cur_def: dict[str, float] = {}
            if def_close is not None and idle > 1e-6:
                dw = _defensive_alloc(def_close, def_rets, dates[j - 1],
                                      mom_lb=def_mom_lb, rf_daily=rf_daily)
                used = sum(dw.values())
                cur_def = {a: idle * dw[a] for a in dw}
                def_ret = float(sum(cur_def[a] * def_rets.loc[dj, a] for a in cur_def
                                    if dj in def_rets.index))
                def_pnl = def_ret + idle * (1 - used) * rf_daily   # leftover → cash
                turn += sum(abs(cur_def.get(a, 0.0) - prev_def.get(a, 0.0))
                            for a in set(cur_def) | set(prev_def))
            c = turn * cost
            prev_w, prev_hedge, prev_def = cur, hedge, cur_def
            net = expo * gross - hedge * spy_today + def_pnl - c
            v_strat.append(v_strat[-1] * (1 + net))
            # baselines: equal-weight basket, fully invested, no overlay; and SPY
            base_g = float(np.mean([rets.loc[dj, tk] for tk in basket]))
            v_base.append(v_base[-1] * (1 + base_g))
            v_spy.append(v_spy[-1] * (1 + (spy.loc[dj] / spy.loc[dates[j - 1]] - 1)))
            cd.append(dj)
        i = end

    out = {
        "horizon": horizon, "cost_bps": cost_bps, "target_vol": target_vol,
        "max_leverage": max_leverage, "regime_floor": regime_floor,
        "market_hedge": market_hedge, "rf_annual": rf_annual,
        "defensive": def_close is not None,
        "inv_vol": inv_vol, "vol_target": vol_target, "regime": regime,
        "strategy": _stats(v_strat, cd), "baseline_ew": _stats(v_base, cd),
        "spy_buyhold": _stats(v_spy, cd),
    }
    step = max(1, len(cd) // 500)
    out["curve"] = [{"date": str(cd[k].date()), "strategy": round(v_strat[k], 4),
                     "baseline": round(v_base[k], 4), "spy": round(v_spy[k], 4)}
                    for k in range(0, len(cd), step)]
    # full daily strategy returns (for honest Sharpe / correlation across sleeves)
    out["daily_returns"] = pd.Series(np.diff(v_strat) / np.array(v_strat[:-1]),
                                     index=cd[1:])
    return out


def _stats(curve: list[float], cd: list) -> dict:
    c = np.array(curve)
    yrs = max((cd[-1] - cd[0]).days / 365.25, 1e-9)
    cagr = c[-1] ** (1 / yrs) - 1
    per = np.diff(c) / c[:-1]
    sharpe = per.mean() / per.std() * np.sqrt(TRADING_DAYS) if per.std() else 0.0
    # Standard downside deviation: RMS of min(r,0) over ALL periods (not the std
    # of just the negative subset, which centers on that subset's own mean and
    # divides by its count instead of N — not the textbook Sortino denominator).
    downside_dev = float(np.sqrt(np.mean(np.minimum(per, 0.0) ** 2)))
    sortino = (per.mean() / downside_dev * np.sqrt(TRADING_DAYS)
               if downside_dev else 0.0)
    peak = np.maximum.accumulate(c)
    dd = (peak - c) / peak
    mdd = float(dd.max())
    calmar = cagr / mdd if mdd > 0 else 0.0
    # time-in-market proxy: fraction of days with non-trivial moves
    return {"cagr_pct": round(cagr * 100, 2), "sharpe": round(sharpe, 2),
            "sortino": round(sortino, 2), "max_dd_pct": round(mdd * 100, 2),
            "calmar": round(calmar, 2), "ann_vol_pct": round(float(per.std() * np.sqrt(TRADING_DAYS) * 100), 2),
            "total_x": round(float(c[-1]), 2)}


def build_score(close: pd.DataFrame, volume: pd.DataFrame, horizon: int = 42,
                neutralize: bool = True) -> pd.DataFrame:
    """Convenience: the default linear composite signal, optionally sector/beta
    neutralised — the same signal the rest of the terminal ranks on."""
    feats = xsection.feature_panel(close, volume)
    fwd = close.shift(-horizon) / close - 1
    score, _ = xsection.composite_scores(feats, fwd, horizon, drop=xsection._ROBUST_DROP)
    if neutralize:
        from app.providers.universe import load_sectors
        score = xsection.neutralize(score, beta=feats["beta_60"],
                                    sector_map=load_sectors())
    return score
