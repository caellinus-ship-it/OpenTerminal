"""Head-to-head: GBT model vs linear composite vs SPY, with anti-overfit stats.

Proves (or disproves) that the gradient-boosted-tree upgrade beats the linear
baseline out-of-sample, and that the edge survives a Deflated Sharpe / PBO test.
"""
import numpy as np
import pandas as pd

from app.providers.universe import load_panel
from app.providers import xsection, model, validation

np.seterr(all="ignore")
HORIZON = 42
N_TRIALS = 40   # honest count of model/param configs explored across this project


def spy_regime(close):
    spy = close["SPY"] if "SPY" in close else close.iloc[:, 0]
    return spy / spy.rolling(200).mean() - 1


def main():
    close, volume = load_panel("10y")
    print(f"universe {close.shape[1]} names, {close.shape[0]} days "
          f"({close.index[0].date()}→{close.index[-1].date()}), horizon={HORIZON}d\n")
    reg = spy_regime(close)

    # --- linear baseline ---
    lin_score, _ = xsection.composite_scores(
        xsection.feature_panel(close, volume),
        close.shift(-HORIZON) / close - 1, drop=xsection._ROBUST_DROP)
    lin = xsection.evaluate_scores(lin_score, close, horizon=HORIZON, regime=reg)

    # --- GBT model (cached walk-forward panel) ---
    print("loading/Training GBT walk-forward score panel…")
    gbt_score = model.walkforward_scores(close, volume, horizon=HORIZON)
    gbt = xsection.evaluate_scores(gbt_score, close, horizon=HORIZON, regime=reg)

    ppy = 252 / HORIZON
    print(f"\n{'metric':<26}{'LINEAR':>12}{'GBT':>12}")
    print("-" * 50)
    rows = [
        ("rank IC", "mean_rank_ic"), ("IC info ratio", "ic_information_ratio"),
        ("decile spread %", "decile_spread_pct"),
        ("long-short hit %", "long_short_hit_pct"),
        ("long-short Sharpe", "long_short_sharpe"),
        ("long-short ann %", "long_short_ann_return_pct"),
        ("IC bull", "ic_bull"), ("IC bear", "ic_bear"),
    ]
    for label, key in rows:
        print(f"{label:<26}{lin.get(key, float('nan')):>12}{gbt.get(key, float('nan')):>12}")

    # --- portfolio backtests (net costs) on each score ---
    print("\nportfolio (top-quintile long-only, net 5bps, daily, no stop):")
    for name, sc in (("LINEAR", lin_score), ("GBT", gbt_score)):
        bt = xsection.backtest_portfolio_stop(close, volume, horizon=HORIZON,
                                              stop=1.0, score=sc)
        s = bt["no_stop"]
        print(f"  {name:<7} CAGR {s['cagr_pct']:>6}%  Sharpe {s['sharpe']:>5}  "
              f"MaxDD {s['max_dd_pct']:>5}%  {s['total_x']}×")
    spy_bt = xsection.backtest_portfolio_stop(close, volume, horizon=HORIZON, stop=1.0)
    sp = spy_bt["spy_buyhold"]
    print(f"  {'SPY':<7} CAGR {sp['cagr_pct']:>6}%  Sharpe {sp['sharpe']:>5}  "
          f"MaxDD {sp['max_dd_pct']:>5}%  {sp['total_x']}×")

    # --- anti-overfit: Deflated Sharpe + PBO ---
    print("\nanti-overfit checks (long-short period returns):")
    for name, ev in (("LINEAR", lin), ("GBT", gbt)):
        dsr = validation.deflated_sharpe(ev["ls_returns"], n_trials=N_TRIALS,
                                         periods_per_year=ppy)
        flag = "✓ REAL" if dsr["significant"] else "✗ not significant"
        print(f"  {name:<7} Sharpe_ann {dsr['sharpe_ann']:>5}  DSR {dsr['dsr']:>5}  "
              f"(thresh SR0/period {dsr['sr0_per_period']}, T={dsr['T']})  {flag}")

    M = pd.DataFrame({"linear": lin["ls_returns"], "gbt": gbt["ls_returns"]}).dropna()
    pbo = validation.pbo_cscv(M)
    print(f"\n  PBO (linear vs gbt): {pbo}")

    print("\nfeature importance (live GBT, permutation):")
    models, names, feats, fwd = model.live_model(close, volume, horizon=HORIZON)
    imp = model.feature_importance(models, names, feats, fwd)
    for k, val in list(imp.items())[:10]:
        print(f"  {k:<16}{val:+.5f}")


if __name__ == "__main__":
    main()
