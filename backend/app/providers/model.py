"""Gradient-boosted-tree cross-sectional return model.

The honest upgrade over the linear IC composite: a HistGradientBoostingRegressor
(sklearn's LightGBM-equivalent) that learns *nonlinear interactions* between the
factor panel and forward cross-sectional excess returns — the approach Gu, Kelly
& Xiu (2020) show beats linear models out-of-sample.

Discipline baked in:
  • Target = forward-horizon **cross-sectional excess return** (stock minus the
    universe mean that day) → learns relative winners, not market beta.
  • Features cross-sectionally **rank-normalised per day** (Numerai-style) →
    stationary inputs, robust to outliers and regime drift.
  • **Walk-forward monthly retrain** with a **purge + embargo** gap so no training
    label overlaps the test window (no leakage).
  • **Seed-averaged ensemble** for stability.
  • Strong regularisation (shallow trees, big leaves, L2) — trees overfit noisy
    financial data fast.

Produces an out-of-sample score panel (date×ticker) with the SAME shape the rest
of the engine (`evaluate`, `portfolio_backtest`, `backtest_portfolio_stop`)
already consumes, so the model drops straight into the existing ranker/backtests.
"""
from __future__ import annotations

import hashlib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from app.config import DATA_DIR
from app.providers.xsection import feature_panel

FEATURE_VERSION = "v1c"  # bump when feature_panel/_PARAMS/target change → busts cache

# Deliberately conservative: shallow, large leaves, regularised. We want a small
# real edge that survives OOS, not a flattering in-sample fit.
_PARAMS = dict(
    loss="squared_error",
    learning_rate=0.04,
    max_iter=200,
    max_leaf_nodes=15,
    min_samples_leaf=300,
    l2_regularization=1.0,
    max_features=0.8,
    early_stopping=False,
)


def _rank_norm(df: pd.DataFrame) -> pd.DataFrame:
    """Cross-sectional rank to [-0.5, 0.5] within each day."""
    return df.rank(axis=1, pct=True) - 0.5


def _long_table(feats: dict[str, pd.DataFrame], fwd: pd.DataFrame
                ) -> tuple[pd.DataFrame, list[str], pd.Index]:
    """Build the (date,ticker)-indexed training table: rank-normed features +
    cross-sectional excess-return label. Rows with any missing value dropped."""
    names = list(feats)
    normed = {k: _rank_norm(v) for k, v in feats.items()}
    label = fwd.sub(fwd.mean(axis=1), axis=0)            # cross-sectional excess
    cols = {k: normed[k].stack() for k in names}
    cols["__y"] = label.stack()
    tbl = pd.DataFrame(cols).dropna()
    dates = fwd.index
    pos = {d: i for i, d in enumerate(dates)}
    tbl["__t"] = tbl.index.get_level_values(0).map(pos).astype(int)
    return tbl, names, dates


def _model(seed: int) -> HistGradientBoostingRegressor:
    return HistGradientBoostingRegressor(random_state=seed, **_PARAMS)


def walkforward_scores(close: pd.DataFrame, volume: pd.DataFrame, horizon: int = 42,
                       train_min: int = 504, step: int = 42, embargo: int = 5,
                       seeds: tuple[int, ...] = (0, 1, 2), market: str = "SPY",
                       train_window: int = 1512, max_train_rows: int = 220_000
                       ) -> pd.DataFrame:
    """Out-of-sample score panel (date×ticker) via walk-forward GBT, refit every
    `step` days on a **rolling** `train_window`-day window (bounds compute and
    keeps the model adaptive), with a purge+embargo gap and a random row cap.
    Cached to disk keyed by data + params (training is slow)."""
    key = _cache_key(close, horizon, train_min, step, embargo, seeds,
                     train_window, max_train_rows)
    cache = DATA_DIR / f"gbt_scores_{key}.pkl"
    if cache.exists():
        return pd.read_pickle(cache)

    feats = feature_panel(close, volume, market=market)
    fwd = close.shift(-horizon) / close - 1
    tbl, names, dates = _long_table(feats, fwd)
    X = tbl[names].to_numpy(np.float32)
    y = tbl["__y"].to_numpy(np.float32)
    t = tbl["__t"].to_numpy()
    idx = tbl.index
    rng = np.random.default_rng(0)

    score = pd.DataFrame(np.nan, index=fwd.index, columns=fwd.columns)
    n = len(dates)
    i = train_min
    while i < n:
        end = min(i + step, n)
        hi = i - horizon - embargo                       # purge + embargo
        lo = max(0, hi - train_window)                   # rolling window
        train_mask = (t >= lo) & (t < hi)
        test_mask = (t >= i) & (t < end)
        if train_mask.sum() < 5000 or test_mask.sum() == 0:
            i = end
            continue
        tr = np.where(train_mask)[0]
        if len(tr) > max_train_rows:                     # cap rows for speed
            tr = rng.choice(tr, max_train_rows, replace=False)
        Xtr, ytr = X[tr], y[tr]
        preds = np.zeros(int(test_mask.sum()), dtype=np.float64)
        for s in seeds:
            m = _model(s).fit(Xtr, ytr)
            preds += m.predict(X[test_mask])
        preds /= len(seeds)
        block = pd.Series(preds, index=idx[test_mask]).unstack()
        score.loc[block.index, block.columns] = block.values
        i = end

    pd.to_pickle(score, cache)
    return score


def live_model(close: pd.DataFrame, volume: pd.DataFrame, horizon: int = 42,
               seeds: tuple[int, ...] = (0, 1, 2), market: str = "SPY",
               train_window: int = 1512, max_train_rows: int = 220_000):
    """Train on the most recent `train_window` days of labelled rows (bounded for
    speed + recency); return (models, names, feats, fwd) for scoring today."""
    feats = feature_panel(close, volume, market=market)
    fwd = close.shift(-horizon) / close - 1
    tbl, names, dates = _long_table(feats, fwd)
    cutoff = len(dates) - train_window
    tbl = tbl[tbl["__t"] >= cutoff]
    if len(tbl) > max_train_rows:
        tbl = tbl.sample(max_train_rows, random_state=0)
    X = tbl[names].to_numpy(np.float32)
    y = tbl["__y"].to_numpy(np.float32)
    models = [_model(s).fit(X, y) for s in seeds]
    return models, names, feats, fwd


def score_latest(models, names, feats) -> pd.Series:
    """Ensemble-predict the most recent day's cross-section (rank-normed)."""
    normed = {k: _rank_norm(v) for k, v in feats.items()}
    last = pd.DataFrame({k: normed[k].iloc[-1] for k in names}).dropna()
    if last.empty:
        return pd.Series(dtype=float)
    Xl = last[names].to_numpy(np.float32)
    pred = np.mean([m.predict(Xl) for m in models], axis=0)
    return pd.Series(pred, index=last.index).sort_values(ascending=False)


def feature_importance(models, names, feats, fwd, sample: int = 20000) -> dict:
    """Permutation importance on a random sample (mean abs prediction change)."""
    from sklearn.inspection import permutation_importance
    tbl, _, _ = _long_table(feats, fwd)
    if len(tbl) > sample:
        tbl = tbl.sample(sample, random_state=0)
    X = tbl[names].to_numpy(np.float32)
    y = tbl["__y"].to_numpy(np.float32)
    r = permutation_importance(models[0], X, y, n_repeats=3, random_state=0,
                               scoring="r2")
    imp = {names[j]: float(r.importances_mean[j]) for j in range(len(names))}
    return dict(sorted(imp.items(), key=lambda kv: -kv[1]))


def _cache_key(close, horizon, train_min, step, embargo, seeds, *extra) -> str:
    h = hashlib.md5()
    h.update(FEATURE_VERSION.encode())
    h.update(f"{horizon}-{train_min}-{step}-{embargo}-{seeds}-{extra}".encode())
    h.update(str(close.shape).encode())
    h.update(str(close.index[-1]).encode())
    h.update(",".join(close.columns).encode())
    return h.hexdigest()[:12]
