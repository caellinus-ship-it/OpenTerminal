"""Anti-overfitting validation: Deflated Sharpe Ratio + Probability of Backtest
Overfitting (Bailey & Lopez de Prado).

The whole point of this project is to NOT repeat the predict_future trap (one
SPY backtest tuned 100 times into a fake Sharpe 3.5). These tools quantify how
much of a reported Sharpe is real vs a multiple-testing artifact.
"""
from __future__ import annotations

import math
import numpy as np
import pandas as pd
from scipy.stats import norm

_EULER = 0.5772156649015329


def sharpe(returns: np.ndarray, periods_per_year: float) -> float:
    r = np.asarray(returns, float)
    if r.std(ddof=1) == 0 or len(r) < 3:
        return 0.0
    return float(r.mean() / r.std(ddof=1) * math.sqrt(periods_per_year))


def deflated_sharpe(returns: pd.Series | np.ndarray, n_trials: int,
                    periods_per_year: float = 6.0) -> dict:
    """Deflated Sharpe Ratio. Adjusts the observed Sharpe for (a) the number of
    independent strategy configurations tried, and (b) non-normal returns
    (skew/kurtosis). DSR is the probability the *true* Sharpe exceeds the
    threshold expected from `n_trials` lucky draws under the null. >0.95 ≈ real.
    """
    r = np.asarray(returns, float)
    r = r[~np.isnan(r)]
    T = len(r)
    if T < 5:
        return {"sharpe_per_period": 0.0, "sharpe_ann": 0.0, "dsr": 0.0,
                "sr0_per_period": 0.0, "n_trials": n_trials, "T": T,
                "significant": False}
    sr = r.mean() / r.std(ddof=1) if r.std(ddof=1) else 0.0          # per-period
    sk = float(pd.Series(r).skew())
    ku = float(pd.Series(r).kurt()) + 3.0                            # non-excess
    # expected max Sharpe under the null from N trials (variance across trials
    # ~ 1/T when trials are independent unit-variance Sharpe estimates)
    n = max(int(n_trials), 1)
    var_trials = 1.0 / T
    if n > 1:
        z1 = norm.ppf(1 - 1.0 / n)
        z2 = norm.ppf(1 - 1.0 / (n * math.e))
        sr0 = math.sqrt(var_trials) * ((1 - _EULER) * z1 + _EULER * z2)
    else:
        sr0 = 0.0
    denom = math.sqrt(max(1e-12, 1 - sk * sr + (ku - 1) / 4.0 * sr * sr))
    dsr = float(norm.cdf(((sr - sr0) * math.sqrt(T - 1)) / denom))
    return {
        "sharpe_per_period": round(float(sr), 4),
        "sharpe_ann": round(float(sr * math.sqrt(periods_per_year)), 3),
        "dsr": round(dsr, 3),
        "sr0_per_period": round(float(sr0), 4),
        "skew": round(sk, 3), "kurtosis": round(ku, 3),
        "n_trials": n, "T": T,
        "significant": bool(dsr > 0.95),
    }


def pbo_cscv(M: pd.DataFrame, n_splits: int = 12) -> dict:
    """Probability of Backtest Overfitting via Combinatorial Symmetric
    Cross-Validation. `M` is a T×N matrix of per-period returns for N strategy
    variants (columns). Splits time into `n_splits` blocks, takes every half-set
    combination as in-sample, picks the IS-best strategy, and checks whether it
    underperforms (below-median OOS) on the complementary half. PBO = fraction of
    splits where the IS winner is OOS-mediocre. High PBO ⇒ backtests don't carry
    over (overfit). Needs N ≥ 2 strategies."""
    from itertools import combinations
    M = M.dropna(how="any")
    T, N = M.shape
    if N < 2 or T < n_splits * 2:
        return {"pbo": None, "note": "need ≥2 strategies and enough history"}
    S = n_splits - (n_splits % 2)
    blocks = np.array_split(np.arange(T), S)
    logits = []
    half = S // 2
    for combo in combinations(range(S), half):
        is_idx = np.concatenate([blocks[b] for b in combo])
        oos_idx = np.concatenate([blocks[b] for b in range(S) if b not in combo])
        is_sr = M.iloc[is_idx].mean() / M.iloc[is_idx].std(ddof=1)
        oos_sr = M.iloc[oos_idx].mean() / M.iloc[oos_idx].std(ddof=1)
        best = is_sr.idxmax()
        rank = oos_sr.rank(pct=True)[best]            # OOS percentile of IS winner
        rank = min(max(float(rank), 1e-6), 1 - 1e-6)
        logits.append(math.log(rank / (1 - rank)))
    logits = np.array(logits)
    pbo = float((logits <= 0).mean())                 # fraction OOS below median
    return {"pbo": round(pbo, 3), "n_combos": len(logits), "n_strategies": N,
            "interpretation": ("low = robust" if pbo < 0.3 else
                               "moderate" if pbo < 0.5 else "high = overfit")}
