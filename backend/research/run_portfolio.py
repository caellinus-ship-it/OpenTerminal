"""Does risk-managed portfolio construction beat the naive top-quintile book?

Stacks three standard, non-curve-fit overlays on the SAME cross-sectional signal:
inverse-vol weighting, a SPY-200dma trend overlay, and volatility targeting.
Shows each lever's marginal contribution, then a robustness sweep over the few
free parameters (target vol, regime MA, vol lookback) so the result isn't a lucky
single configuration. Daily-compounded → honest Sharpe / Sortino / MaxDD / Calmar.
"""
import numpy as np
import pandas as pd

from app.providers.universe import load_panel, load_defensive
from app.providers import portfolio_engine as pe

np.seterr(all="ignore")
H = 42


def line(name, s):
    print(f"  {name:<26} CAGR {s['cagr_pct']:>6}%  Shrp {s['sharpe']:>5}  "
          f"Sortino {s['sortino']:>5}  Vol {s['ann_vol_pct']:>5}%  "
          f"MaxDD {s['max_dd_pct']:>5}%  Calmar {s['calmar']:>5}  {s['total_x']}×")


def main():
    close, volume = load_panel("10y")
    print(f"universe {close.shape[1]} names  {close.index[0].date()}→{close.index[-1].date()}  "
          f"horizon {H}d, costs 5bps\n")
    score = pe.build_score(close, volume, horizon=H, neutralize=True)

    print("── ablation: add one lever at a time (linear+neutral signal) ──")
    configs = [
        ("0 naive equal-weight", dict(inv_vol=False, vol_target=False, regime=False)),
        ("1 + inverse-vol wt",   dict(inv_vol=True,  vol_target=False, regime=False)),
        ("2 + trend overlay",    dict(inv_vol=True,  vol_target=False, regime=True)),
        ("3 + vol-target(10%)",  dict(inv_vol=True,  vol_target=True,  regime=True)),
    ]
    base = None
    for name, kw in configs:
        r = pe.backtest(close, volume, score, horizon=H, target_vol=0.10,
                        max_leverage=1.0, regime_floor=0.0, **kw)
        line(name, r["strategy"])
        base = r
    line("SPY buy & hold", base["spy_buyhold"])

    print("\n── allow modest leverage in calm/uptrend (vol-target can lever up) ──")
    for lev in (1.0, 1.5, 2.0):
        r = pe.backtest(close, volume, score, horizon=H, target_vol=0.10,
                        max_leverage=lev, regime_floor=0.0,
                        inv_vol=True, vol_target=True, regime=True)
        line(f"max_leverage {lev:>3}", r["strategy"])

    print("\n── robustness sweep (full stack, max_lev 1.5) ──")
    print("  target_vol:")
    for tv in (0.08, 0.10, 0.12, 0.15):
        r = pe.backtest(close, volume, score, horizon=H, target_vol=tv,
                        max_leverage=1.5, inv_vol=True, vol_target=True, regime=True)
        line(f"    tv={tv:.0%}", r["strategy"])
    print("  regime MA:")
    for ma in (150, 200, 250):
        r = pe.backtest(close, volume, score, horizon=H, target_vol=0.10,
                        max_leverage=1.5, regime_ma=ma, inv_vol=True,
                        vol_target=True, regime=True)
        line(f"    ma={ma}", r["strategy"])
    print("  vol lookback:")
    for lb in (40, 60, 90):
        r = pe.backtest(close, volume, score, horizon=H, target_vol=0.10,
                        max_leverage=1.5, vol_lookback=lb, inv_vol=True,
                        vol_target=True, regime=True)
        line(f"    lb={lb}", r["strategy"])

    print("  horizon (basket rebalance freq):")
    for h in (21, 42, 63):
        sc = pe.build_score(close, volume, horizon=h, neutralize=True)
        r = pe.backtest(close, volume, sc, horizon=h, target_vol=0.10,
                        max_leverage=1.5, inv_vol=True, vol_target=True, regime=True)
        line(f"    h={h}", r["strategy"])

    print("\n── add market hedge + risk-free carry on idle cash ──")
    for mh in (0.0, 0.5, 1.0):
        r = pe.backtest(close, volume, score, horizon=H, target_vol=0.10,
                        max_leverage=1.5, inv_vol=True, vol_target=True, regime=True,
                        market_hedge=mh, rf_annual=0.02)
        line(f"  hedge={mh}", r["strategy"])

    # ── recommended config + anti-overfitting (Deflated Sharpe) ──
    from app.providers import validation
    dclose, _ = load_defensive("10y")
    print("\n══ RECOMMENDED risk-managed config vs the starting point ══")
    naive = pe.backtest(close, volume, score, horizon=H, inv_vol=False,
                        vol_target=False, regime=False, max_leverage=1.0)
    rec = pe.backtest(close, volume, score, horizon=H, target_vol=0.09,
                      max_leverage=1.5, inv_vol=True, vol_target=True, regime=True,
                      market_hedge=0.5, rf_annual=0.02, vol_halflife=60,
                      def_close=dclose, def_mom_lb=252)
    low = pe.backtest(close, volume, score, horizon=H, target_vol=0.08,
                      max_leverage=1.5, inv_vol=True, vol_target=True, regime=True,
                      market_hedge=0.5, rf_annual=0.02, vol_halflife=60,
                      def_close=dclose, def_mom_lb=252)
    line("starting top-quintile book", naive["strategy"])
    line("RISK-MANAGED (balanced)", rec["strategy"])
    line("RISK-MANAGED (low-vol 8%)", low["strategy"])
    line("SPY buy & hold", rec["spy_buyhold"])
    dr = rec["daily_returns"].dropna().to_numpy()
    dsr = validation.deflated_sharpe(dr, n_trials=60, periods_per_year=252)
    print(f"\n  Deflated Sharpe (n_trials=60): DSR={dsr['dsr']}  "
          f"Sharpe_ann={dsr['sharpe_ann']}  SR0/period={dsr['sr0_per_period']}  "
          f"{'✓ significant' if dsr['significant'] else '✗ not significant'}")


if __name__ == "__main__":
    main()
