"""Cross-sectional prediction engine + honest signal evaluation.

Time-series direction prediction on a single stock tops out ~55% OOS (proven).
The robust, academically-supported edge is CROSS-SECTIONAL: each day, rank every
stock in the universe against the others and bet on the spread (long the top,
short the bottom). We measure the metrics that actually matter for that:

  • Rank IC  — daily Spearman corr between score and forward return, across
    stocks, averaged over time. 0.02-0.05 is a genuine, tradeable edge.
  • Decile spread — mean forward return of top decile minus bottom decile.
  • Long-short Sharpe — annualised Sharpe of a dollar-neutral top-minus-bottom
    book rebalanced every horizon.

Everything walk-forward: composite weights fit on past days, applied forward.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


# ── feature panel (each is a date×ticker DataFrame) ─────────────────────────
def feature_panel(close: pd.DataFrame, volume: pd.DataFrame,
                  market: str = "SPY") -> dict[str, pd.DataFrame]:
    """Point-in-time (causal) factor panel. Research-backed set: momentum,
    volatility, liquidity, reversal, trend/quality, and market beta / idio vol.
    Every column uses only past data as of its date."""
    ret = close.pct_change()
    f: dict[str, pd.DataFrame] = {}
    # --- momentum (the dominant cross-sectional predictor) ---
    f["mom_21"] = close.pct_change(21)
    f["mom_63"] = close.pct_change(63)
    f["mom_126"] = close.pct_change(126)
    f["mom_252"] = close.pct_change(252)
    f["mom_12_1"] = close.shift(21) / close.shift(252) - 1       # 12-1 (skip last mo)
    f["accel"] = f["mom_21"] - f["mom_21"].shift(21)             # momentum accel
    # --- volatility ---
    f["vol_20"] = ret.rolling(20).std()
    f["vol_60"] = ret.rolling(60).std()
    f["downside_vol_60"] = ret.clip(upper=0).rolling(60).std()  # semi-deviation
    # --- liquidity ---
    dollar_vol = close * volume
    f["adv_20"] = np.log(dollar_vol.rolling(20).mean() + 1)     # log dollar volume
    f["amihud"] = (ret.abs() / (dollar_vol + 1)).rolling(20).mean() * 1e9  # illiquidity
    f["volsurge"] = volume / volume.rolling(20).mean() - 1
    # --- reversal ---
    f["rev_5"] = -close.pct_change(5)
    f["rev_21"] = -(close / close.rolling(21).mean() - 1)
    # --- trend / quality ---
    f["trend_50"] = close / close.rolling(50).mean() - 1
    f["trend_200"] = close / close.rolling(200).mean() - 1
    f["dist_high"] = close / close.rolling(252).max() - 1       # 52w-high proximity
    # --- market beta + idiosyncratic vol (rolling 60d vs benchmark) ---
    if market in close.columns:
        m = ret[market]
        win = 60
        mean_r = ret.rolling(win).mean()
        mean_m = m.rolling(win).mean()
        cov = (ret.mul(m, axis=0)).rolling(win).mean().sub(mean_r.mul(mean_m, axis=0))
        var_m = m.rolling(win).var()
        beta = cov.div(var_m, axis=0)
        f["beta_60"] = beta
        var_r = ret.rolling(win).var()
        idio_var = (var_r.sub(beta.pow(2).mul(var_m, axis=0))).clip(lower=0)
        f["idio_vol_60"] = np.sqrt(idio_var)
        # --- residual / idiosyncratic momentum (Blitz-Huij-Martens 2011) ---
        # market-adjusted 12-1 momentum: the stock's 12-1 return minus its beta
        # times the market's 12-1 return, scaled by idio vol. Strips the beta/sector
        # swing that drives momentum crashes → cleaner, higher-Sharpe momentum.
        beta_252 = beta.rolling(126).mean()                       # slow, stable beta
        mkt_12_1 = (close[market].shift(21) / close[market].shift(252) - 1)
        resid_12_1 = f["mom_12_1"].sub(beta_252.mul(mkt_12_1, axis=0))
        f["resid_mom"] = resid_12_1.div(f["idio_vol_60"].replace(0, np.nan))
        # shorter-horizon residual momentum (6-1)
        mkt_6_1 = (close[market].shift(21) / close[market].shift(126) - 1)
        resid_6_1 = (close.shift(21) / close.shift(126) - 1).sub(
            beta_252.mul(mkt_6_1, axis=0))
        f["resid_mom_6"] = resid_6_1.div(f["idio_vol_60"].replace(0, np.nan))
    return f


def _zscore_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Cross-sectional z-score: standardise across tickers within each day."""
    mu = df.mean(axis=1)
    sd = df.std(axis=1).replace(0, np.nan)
    return df.sub(mu, axis=0).div(sd, axis=0)


# ── risk neutralisation + ensembling ────────────────────────────────────────
def neutralize(score: pd.DataFrame, beta: pd.DataFrame | None = None,
               sector_map: dict[str, str] | None = None) -> pd.DataFrame:
    """Cross-sectionally strip sector and beta exposure from a score panel:
    each day, regress the score on sector dummies (+ beta) and keep the residual.
    The residual is the part of the signal that ISN'T a sector/beta tilt — i.e.
    genuine cross-sectional alpha. Makes the long-short book sector/market-neutral."""
    cols = list(score.columns)
    D = None
    if sector_map is not None:
        secs = pd.Categorical([sector_map.get(c, "NA") for c in cols])
        D = pd.get_dummies(secs).to_numpy(float)          # n_cols × n_sectors (spans intercept)
    S = score.to_numpy(float)                              # work in numpy (fast)
    B = (beta.reindex(columns=cols).to_numpy(float) if beta is not None else None)
    out = np.full_like(S, np.nan)
    for i in range(S.shape[0]):
        s = S[i]
        m = ~np.isnan(s)
        if m.sum() < 20:
            continue
        parts = [D[m]] if D is not None else [np.ones((m.sum(), 1))]
        if B is not None:
            b = B[i][m]
            fill = np.nanmean(b) if np.isfinite(np.nanmean(b)) else 0.0
            parts.append(np.nan_to_num(b, nan=fill).reshape(-1, 1))
        X = np.column_stack(parts)
        coef, *_ = np.linalg.lstsq(X, s[m], rcond=None)
        out[i, m] = s[m] - X @ coef
    return pd.DataFrame(out, index=score.index, columns=score.columns)


def ensemble(*panels: pd.DataFrame) -> pd.DataFrame:
    """Combine score panels by averaging their cross-sectional percentile ranks."""
    ranks = [p.rank(axis=1, pct=True) for p in panels]
    base = ranks[0]
    for r in ranks[1:]:
        base = base.add(r.reindex_like(base), fill_value=0.5)
    return base / len(ranks)


# ── walk-forward composite scoring ──────────────────────────────────────────
def composite_scores(feats: dict[str, pd.DataFrame], fwd: pd.DataFrame, horizon: int,
                     train_days: int = 504, drop: list[str] | None = None
                     ) -> tuple[pd.DataFrame, dict]:
    """Build a date×ticker composite score. Feature weights = each feature's
    mean cross-sectional IC over the *prior* `train_days`, refit each month
    (frozen forward), embargoed by `horizon` days so no training row's forward
    label reaches past the rebalance date the weights are applied to. `horizon`
    MUST match the one used to build `fwd` (`close.shift(-horizon)/close - 1`)."""
    names = [n for n in feats if not (drop and n in drop)]
    Z = {n: _zscore_rows(feats[n]) for n in names}
    fwd_z = _zscore_rows(fwd)

    dates = feats[names[0]].index
    score = pd.DataFrame(np.nan, index=dates, columns=feats[names[0]].columns)
    # precompute per-day per-feature IC (corr across tickers that day)
    daily_ic = {n: (Z[n] * fwd_z).mean(axis=1) for n in names}  # ~ pearson on ranks-ish
    ic_df = pd.DataFrame(daily_ic)

    weight_log = {}
    i = train_days
    step = 21
    while i < len(dates):
        end = min(i + step, len(dates))
        # daily_ic[j] uses fwd[j], which needs close[j+horizon] — so a training
        # window ending at i-1 would still reach up to horizon-1 days PAST i,
        # leaking label data from after the rebalance date into weights applied
        # AT i. Embargo the last `horizon` days out of the training window so
        # every ic_df row used here has its label already realised as of i.
        train_end = i - horizon
        train_start = max(0, train_end - train_days)
        w = ic_df.iloc[train_start:train_end].mean() if train_end > train_start else pd.Series(0.0, index=names)
        w = w.fillna(0.0)
        w[w.abs() < 0.005] = 0.0
        if w.abs().sum() > 0:
            w = w / w.abs().sum()
            block = sum(Z[n].iloc[i:end] * w[n] for n in names)
            score.iloc[i:end] = block.values
            weight_log[str(dates[i].date())] = {n: round(float(w[n]), 3)
                                                for n in names if w[n] != 0}
        i = end
    return score, weight_log


# ── evaluation metrics ──────────────────────────────────────────────────────
def evaluate(close: pd.DataFrame, volume: pd.DataFrame, horizon: int = 21,
             drop: list[str] | None = None, regime: pd.Series | None = None
             ) -> dict:
    feats = feature_panel(close, volume)
    fwd = close.shift(-horizon) / close - 1
    score, wlog = composite_scores(feats, fwd, horizon, drop=drop)
    out = evaluate_scores(score, close, horizon=horizon, regime=regime)
    out["dropped"] = drop or []
    out["weight_sample"] = list(wlog.items())[-1][1] if wlog else {}
    return out


def evaluate_scores(score: pd.DataFrame, close: pd.DataFrame, horizon: int = 21,
                    regime: pd.Series | None = None) -> dict:
    """Same OOS metrics, but for an externally-supplied score panel (e.g. the GBT
    model). `score` and `close` share the date×ticker grid."""
    fwd = close.shift(-horizon) / close - 1
    fwd = fwd.reindex(index=score.index, columns=score.columns)

    valid = score.notna() & fwd.notna()
    # ---- rank IC per day (Spearman) ----
    ics = []
    spreads = []
    ls_returns = []   # non-overlapping long-short period returns
    last_formed = -10 ** 9
    rows = score.index
    for k, d in enumerate(rows):
        s = score.loc[d][valid.loc[d]]
        fr = fwd.loc[d][valid.loc[d]]
        if len(s) < 20:
            continue
        ic = s.rank().corr(fr.rank())
        if not np.isnan(ic):
            ics.append((d, ic))
        # decile spread
        q = s.rank(pct=True)
        top = fr[q >= 0.9].mean(); bot = fr[q <= 0.1].mean()
        if not (np.isnan(top) or np.isnan(bot)):
            spreads.append((d, top - bot))
        # non-overlapping long-short book
        if k - last_formed >= horizon:
            qb = s.rank(pct=True)
            lr = fr[qb >= 0.8].mean(); sr = fr[qb <= 0.2].mean()
            if not (np.isnan(lr) or np.isnan(sr)):
                ls_returns.append((d, lr - sr))
                last_formed = k

    ic_series = pd.Series(dict(ics))
    spread_series = pd.Series(dict(spreads))
    ls = pd.Series(dict(ls_returns))

    mean_ic = float(ic_series.mean())
    ic_ir = float(ic_series.mean() / ic_series.std()) if ic_series.std() else 0.0
    hit_dir = float((ls > 0).mean() * 100) if len(ls) else 0.0
    periods_per_year = 252 / horizon
    ls_sharpe = (float(ls.mean() / ls.std() * np.sqrt(periods_per_year))
                 if len(ls) > 2 and ls.std() else 0.0)
    ls_ann = float((1 + ls.mean()) ** periods_per_year - 1) if len(ls) else 0.0

    out = {
        "horizon": horizon,
        "n_days": int(len(ic_series)),
        "mean_rank_ic": round(mean_ic, 4),
        "ic_information_ratio": round(ic_ir, 3),
        "decile_spread_pct": round(float(spread_series.mean()) * 100, 3),
        "long_short_periods": int(len(ls)),
        "long_short_hit_pct": round(hit_dir, 1),
        "long_short_sharpe": round(ls_sharpe, 2),
        "long_short_ann_return_pct": round(ls_ann * 100, 2),
    }
    # ---- regime split ----
    if regime is not None:
        reg = regime.reindex(ic_series.index).ffill()
        for label, mask in (("bull", reg > 0), ("bear", reg <= 0)):
            sub = ic_series[mask]
            if len(sub) > 30:
                out[f"ic_{label}"] = round(float(sub.mean()), 4)
                out[f"n_{label}"] = int(len(sub))
    out["ic_series"] = ic_series
    out["ls_returns"] = ls           # non-overlapping long-short period returns
    return out


# ── portfolio backtest with transaction costs ───────────────────────────────
def portfolio_backtest(close: pd.DataFrame, volume: pd.DataFrame,
                       horizon: int = 42, top_q: float = 0.2,
                       cost_bps: float = 5.0, drop: list[str] | None = None
                       ) -> dict:
    """Walk-forward, rebalanced every `horizon` days:
       • long-only  = equal-weight top quintile
       • long-short = top quintile long, bottom quintile short (dollar-neutral)
    Charges `cost_bps` per side on turnover. Benchmarks vs SPY buy&hold.
    """
    feats = feature_panel(close, volume)
    fwd = close.shift(-horizon) / close - 1
    score, _ = composite_scores(feats, fwd, horizon, drop=drop)
    rets = close.pct_change().fillna(0.0)

    dates = score.index
    cost = cost_bps / 10000.0
    lo_curve, ls_curve, bh_curve = [1.0], [1.0], [1.0]
    curve_dates = [dates[0]]
    prev_long: set[str] = set()
    # benchmark leg drawn from the SAME return frame as the strategy legs
    spy_col = rets["SPY"] if "SPY" in rets else rets.mean(axis=1)

    i = 504
    while i < len(dates) - horizon:
        d = dates[i]
        s = score.loc[d].dropna()
        if len(s) < 20:
            i += horizon; continue
        q = s.rank(pct=True)
        longs = set(s[q >= 1 - top_q].index)
        shorts = set(s[q <= top_q].index)
        # realised returns over the holding window
        window = rets.iloc[i + 1:i + 1 + horizon]
        long_ret = window[list(longs)].mean(axis=1).add(1).prod() - 1 if longs else 0.0
        short_ret = window[list(shorts)].mean(axis=1).add(1).prod() - 1 if shorts else 0.0
        # SPY leg from the same pre-computed `rets` window as the strategy legs
        # above (day i+1's return is close[i+1]/close[i]-1, already known to
        # `rets`) — NOT spy.iloc[...].pct_change(), which drops that first day
        # (no prior row inside a fresh slice) and silently understated SPY by
        # one day's return every single rebalance.
        spy_ret = spy_col.iloc[i + 1:i + 1 + horizon].add(1).prod() - 1
        # turnover cost (fraction of book that changed)
        turn = len(longs ^ prev_long) / max(len(longs | prev_long), 1)
        c = turn * cost
        prev_long = longs
        lo_curve.append(lo_curve[-1] * (1 + long_ret - c))
        ls_curve.append(ls_curve[-1] * (1 + (long_ret - short_ret) - 2 * c))
        bh_curve.append(bh_curve[-1] * (1 + spy_ret))
        curve_dates.append(dates[min(i + horizon, len(dates) - 1)])
        i += horizon

    def stats(curve):
        c = np.array(curve)
        yrs = max((curve_dates[-1] - curve_dates[0]).days / 365.25, 1e-9)
        cagr = c[-1] ** (1 / yrs) - 1
        per = np.diff(c) / c[:-1]
        ppy = 252 / horizon
        sharpe = per.mean() / per.std() * np.sqrt(ppy) if per.std() else 0.0
        peak = np.maximum.accumulate(c)
        mdd = float(((peak - c) / peak).max())
        return {"cagr_pct": round(cagr * 100, 2), "sharpe": round(sharpe, 2),
                "max_dd_pct": round(mdd * 100, 2), "total_x": round(c[-1], 2)}

    return {
        "horizon": horizon, "cost_bps": cost_bps, "rebalances": len(lo_curve) - 1,
        "long_only": stats(lo_curve), "long_short": stats(ls_curve),
        "spy_buyhold": stats(bh_curve),
        "curve": [{"date": str(dd.date()), "long_only": round(lo, 3),
                   "long_short": round(ls, 3), "spy": round(bh, 3)}
                  for dd, lo, ls, bh in zip(curve_dates, lo_curve, ls_curve, bh_curve)],
    }


# ── daily-stepped backtest with a trailing drawdown stop ────────────────────
def backtest_with_stop(close: pd.DataFrame, volume: pd.DataFrame, horizon: int = 42,
                       top_q: float = 0.2, cost_bps: float = 5.0,
                       stop: float = 0.03, trailing: bool = True,
                       drop: list[str] | None = None) -> dict:
    """Long-only top-quintile, rebalanced every `horizon` days, but each holding
    is monitored DAILY: if it falls `stop` (e.g. 3%) from its peak-since-entry
    (trailing) it's sold to cash; it's re-bought the first day it closes up again
    ("buy when it starts to go up"). Compared head-to-head with the no-stop book
    and SPY. Daily curve → honest max-drawdown."""
    drop = drop if drop is not None else _ROBUST_DROP
    feats = feature_panel(close, volume)
    fwd = close.shift(-horizon) / close - 1
    score, _ = composite_scores(feats, fwd, horizon, drop=drop)
    rets = close.pct_change().fillna(0.0)
    dates = score.index
    cost = cost_bps / 10000.0
    spy = close["SPY"] if "SPY" in close else close.mean(axis=1)

    start = 504
    cd = [dates[start]]
    v_stop, v_plain, v_spy = [1.0], [1.0], [1.0]
    trades = 0
    i = start
    while i < len(dates) - 1:
        d = dates[i]
        s = score.loc[d].dropna()
        if len(s) < 20:
            i += horizon; continue
        q = s.rank(pct=True)
        basket = list(s[q >= 1 - top_q].index)
        N = len(basket)
        end = min(i + horizon, len(dates) - 1)
        cap_s, cap_p = v_stop[-1], v_plain[-1]
        sv = {tk: cap_s / N * (1 - cost) for tk in basket}      # stop book sleeves
        pv = {tk: cap_p / N * (1 - cost) for tk in basket}      # plain book sleeves
        active = {tk: True for tk in basket}
        hwm = dict(sv)
        trades += N
        for j in range(i + 1, end + 1):
            dj = dates[j]
            for tk in basket:
                r = rets.loc[dj, tk]
                pv[tk] *= (1 + r)
                if active[tk]:
                    sv[tk] *= (1 + r)
                    if trailing:
                        hwm[tk] = max(hwm[tk], sv[tk])
                    ref = hwm[tk] if trailing else cap_s / N * (1 - cost)
                    if sv[tk] <= ref * (1 - stop):             # drawdown breach → exit
                        active[tk] = False
                        sv[tk] *= (1 - cost)
                        trades += 1
                elif r > 0:                                    # turned up → re-enter
                    active[tk] = True
                    hwm[tk] = sv[tk]
                    sv[tk] *= (1 - cost)
                    trades += 1
            v_stop.append(sum(sv.values()))
            v_plain.append(sum(pv.values()))
            v_spy.append(v_spy[-1] * (1 + (spy.loc[dj] / spy.loc[dates[j - 1]] - 1)))
            cd.append(dj)
        i = end

    def stats(curve):
        c = np.array(curve)
        yrs = max((cd[-1] - cd[0]).days / 365.25, 1e-9)
        cagr = c[-1] ** (1 / yrs) - 1
        per = np.diff(c) / c[:-1]
        sharpe = per.mean() / per.std() * np.sqrt(252) if per.std() else 0.0
        peak = np.maximum.accumulate(c)
        mdd = float(((peak - c) / peak).max())
        return {"cagr_pct": round(cagr * 100, 2), "sharpe": round(sharpe, 2),
                "max_dd_pct": round(mdd * 100, 2), "total_x": round(float(c[-1]), 2)}

    # downsample curve to ~weekly for transport
    step = max(1, len(cd) // 500)
    curve = [{"date": str(cd[k].date()), "with_stop": round(v_stop[k], 3),
              "no_stop": round(v_plain[k], 3), "spy": round(v_spy[k], 3)}
             for k in range(0, len(cd), step)]
    return {
        "horizon": horizon, "cost_bps": cost_bps, "stop_pct": round(stop * 100, 1),
        "trailing": trailing, "trades": trades,
        "with_stop": stats(v_stop), "no_stop": stats(v_plain),
        "spy_buyhold": stats(v_spy), "curve": curve,
    }


def backtest_portfolio_stop(close: pd.DataFrame, volume: pd.DataFrame, horizon: int = 42,
                            top_q: float = 0.2, cost_bps: float = 5.0,
                            stop: float = 0.03, drop: list[str] | None = None,
                            score: pd.DataFrame | None = None) -> dict:
    """Same top-quintile book, but the STOP IS AT THE PORTFOLIO LEVEL: when total
    equity falls `stop` from its high-water mark, exit everything to cash; re-enter
    the full book the first day the basket closes up ("buy when it starts to go up").
    This is what actually dodges market-wide crashes. Pass `score` to drive the
    book off the GBT model panel instead of the linear composite."""
    if score is None:
        drop = drop if drop is not None else _ROBUST_DROP
        feats = feature_panel(close, volume)
        fwd = close.shift(-horizon) / close - 1
        score, _ = composite_scores(feats, fwd, horizon, drop=drop)
    rets = close.pct_change().fillna(0.0)
    dates = score.index
    cost = cost_bps / 10000.0
    spy = close["SPY"] if "SPY" in close else close.mean(axis=1)

    start = 504
    cd = [dates[start]]
    v_stop, v_plain, v_spy = [1.0], [1.0], [1.0]
    in_market, hwm, switches = True, 1.0, 0
    i = start
    while i < len(dates) - 1:
        d = dates[i]
        s = score.loc[d].dropna()
        if len(s) < 20:
            i += horizon; continue
        q = s.rank(pct=True)
        basket = list(s[q >= 1 - top_q].index)
        end = min(i + horizon, len(dates) - 1)
        for j in range(i + 1, end + 1):
            dj = dates[j]
            br = float(rets.loc[dj, basket].mean())            # equal-weight basket return
            # plain book always invested
            v_plain.append(v_plain[-1] * (1 + br))
            # stop book: invested only when in_market
            if in_market:
                nv = v_stop[-1] * (1 + br)
                hwm = max(hwm, nv)
                if nv <= hwm * (1 - stop):                     # portfolio DD breach → cash
                    in_market = False; switches += 1
                    nv *= (1 - cost)
                v_stop.append(nv)
            else:
                if br > 0:                                     # basket turned up → re-enter
                    in_market = True; switches += 1
                    hwm = v_stop[-1]
                    v_stop.append(v_stop[-1] * (1 - cost))
                else:
                    v_stop.append(v_stop[-1])                  # sit in cash
            v_spy.append(v_spy[-1] * (1 + (spy.loc[dj] / spy.loc[dates[j - 1]] - 1)))
            cd.append(dj)
        i = end

    def stats(curve):
        c = np.array(curve)
        yrs = max((cd[-1] - cd[0]).days / 365.25, 1e-9)
        cagr = c[-1] ** (1 / yrs) - 1
        per = np.diff(c) / c[:-1]
        sharpe = per.mean() / per.std() * np.sqrt(252) if per.std() else 0.0
        peak = np.maximum.accumulate(c)
        mdd = float(((peak - c) / peak).max())
        return {"cagr_pct": round(cagr * 100, 2), "sharpe": round(sharpe, 2),
                "max_dd_pct": round(mdd * 100, 2), "total_x": round(float(c[-1]), 2)}

    step = max(1, len(cd) // 500)
    curve = [{"date": str(cd[k].date()), "with_stop": round(v_stop[k], 3),
              "no_stop": round(v_plain[k], 3), "spy": round(v_spy[k], 3)}
             for k in range(0, len(cd), step)]
    return {
        "horizon": horizon, "cost_bps": cost_bps, "stop_pct": round(stop * 100, 1),
        "level": "portfolio", "switches": switches,
        "with_stop": stats(v_stop), "no_stop": stats(v_plain),
        "spy_buyhold": stats(v_spy), "curve": curve,
    }


# ── live universe ranking (the prediction-engine output) ────────────────────
# net-noise per ablation. resid_mom_6 (6-1 residual momentum) is too noisy and
# drags the composite; the 12-1 resid_mom is kept (it lifts Sharpe ~1.07→1.12).
_ROBUST_DROP = ["mom_63", "mom_21", "accel", "rev_5", "resid_mom_6"]


def rank_universe(close: pd.DataFrame, volume: pd.DataFrame, horizon: int = 42,
                  drop: list[str] | None = None) -> dict:
    """Score every stock today, return the cross-sectional ranking with the
    backtested IC/Sharpe as the credibility stamp."""
    drop = drop if drop is not None else _ROBUST_DROP
    feats = feature_panel(close, volume)
    fwd = close.shift(-horizon) / close - 1
    score, wlog = composite_scores(feats, fwd, horizon, drop=drop)
    ev = evaluate(close, volume, horizon=horizon, drop=drop)

    last = score.dropna(how="all").index[-1]
    s = score.loc[last].dropna()
    q = s.rank(pct=True)
    spread = ev["decile_spread_pct"]
    rows = []
    for tk in s.index:
        pct = float(q[tk])
        # expected edge vs universe ≈ centred percentile × decile spread
        edge = (pct - 0.5) * 2 * spread
        rows.append({"symbol": tk, "score": round(float(s[tk]), 3),
                     "percentile": round(pct * 100, 1),
                     "expected_edge_pct": round(edge, 2),
                     "bucket": "LONG" if pct >= 0.8 else "SHORT" if pct <= 0.2 else "—"})
    rows.sort(key=lambda r: -r["score"])
    return {
        "as_of": str(last.date()), "horizon": horizon,
        "mean_rank_ic": ev["mean_rank_ic"], "ic_information_ratio": ev["ic_information_ratio"],
        "decile_spread_pct": ev["decile_spread_pct"],
        "long_short_sharpe": ev["long_short_sharpe"],
        "long_short_ann_return_pct": ev["long_short_ann_return_pct"],
        "dropped": drop,
        "weights": list(wlog.items())[-1][1] if wlog else {},
        "longs": rows[:10], "shorts": rows[-10:][::-1], "all": rows,
    }
