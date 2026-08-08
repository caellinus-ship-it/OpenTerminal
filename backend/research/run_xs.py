"""Evaluate the cross-sectional engine on the cached universe."""
import numpy as np
import pandas as pd

from app.providers.universe import load_panel
from app.providers import xsection

np.seterr(all="ignore")


def spy_regime(close):
    spy = close["SPY"] if "SPY" in close else close.iloc[:, 0]
    return (spy / spy.rolling(200).mean() - 1)  # >0 = above 200d MA


def main():
    close, volume = load_panel("10y")
    print(f"universe: {close.shape[1]} tickers, {close.shape[0]} days "
          f"({close.index[0].date()}→{close.index[-1].date()})\n")
    reg = spy_regime(close)

    print(f"{'H':>3} {'IC':>7} {'IC_IR':>6} {'decile%':>8} {'LS_hit%':>8} "
          f"{'LS_Shrp':>8} {'LS_ann%':>8} {'ICbull':>7} {'ICbear':>7}")
    print("-" * 72)
    results = {}
    for h in (5, 10, 21, 42, 63):
        r = xsection.evaluate(close, volume, horizon=h, regime=reg)
        results[h] = r
        print(f"{h:>3} {r['mean_rank_ic']:>7.4f} {r['ic_information_ratio']:>6.2f} "
              f"{r['decile_spread_pct']:>8.3f} {r['long_short_hit_pct']:>8.1f} "
              f"{r['long_short_sharpe']:>8.2f} {r['long_short_ann_return_pct']:>8.2f} "
              f"{r.get('ic_bull', float('nan')):>7.4f} {r.get('ic_bear', float('nan')):>7.4f}")

    # feature ablation at the best horizon (by IC IR)
    best_h = max(results, key=lambda h: results[h]["ic_information_ratio"])
    print(f"\nfeature ablation @ horizon={best_h} (drop one, see IC change):")
    base = results[best_h]["mean_rank_ic"]
    feats = list(xsection.feature_panel(close, volume).keys())
    rows = []
    for fdrop in feats:
        r = xsection.evaluate(close, volume, horizon=best_h, drop=[fdrop])
        rows.append((fdrop, r["mean_rank_ic"], r["mean_rank_ic"] - base))
    rows.sort(key=lambda x: x[2])  # most negative delta = most important feature
    print(f"  base IC={base:.4f}")
    for name, ic, delta in rows:
        tag = "  <-- hurts to drop (important)" if delta < -0.0005 else (
              "  <-- helps to drop (noise)" if delta > 0.0005 else "")
        print(f"  drop {name:<10} IC={ic:.4f}  Δ={delta:+.4f}{tag}")

    print(f"\nsample weights (most recent refit, h={best_h}):")
    print(" ", results[best_h]["weight_sample"])


if __name__ == "__main__":
    main()
