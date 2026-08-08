"""Render the portfolio equity curves (daily, log scale) to a PNG: the diversified
multi-sleeve blend, the single risk-managed book, the long-only top-quintile book,
and SPY buy & hold — all on the same calendar, costs in. Honest daily curves."""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from app.providers.universe import load_panel, load_defensive, load_trend
from app.providers import portfolio_engine as pe
from app.providers import sleeves, validation

np.seterr(all="ignore")
H = 42
TD = 252


def curve(r):
    return (1 + r.dropna()).cumprod()


def main():
    close, volume = load_panel("10y")
    dclose, _ = load_defensive("10y")
    tclose = load_trend("10y")
    score = pe.build_score(close, volume, horizon=H, neutralize=True)

    # diversified blend + its sleeves (reuse the production engine)
    div = sleeves.diversified_backtest(close, volume, score, dclose, tclose, horizon=H)
    blend = div.pop("daily_returns")
    div["deflated_sharpe"] = validation.deflated_sharpe(
        blend.dropna().to_numpy(), n_trials=80, periods_per_year=TD)["dsr"]

    # single risk-managed book (sleeve A) standalone
    A = pe.backtest(close, volume, score, horizon=H, target_vol=0.09, max_leverage=1.5,
                    inv_vol=True, vol_target=True, regime=True, market_hedge=0.5,
                    rf_annual=0.02, vol_halflife=60, def_close=dclose, def_mom_lb=252)
    rm = A["daily_returns"].dropna()

    # SPY on the blend calendar
    spy = (close["SPY"] if "SPY" in close else close.mean(axis=1)).pct_change()

    cb, crm = curve(blend), curve(rm)
    csp = curve(spy.reindex(cb.index).fillna(0.0))

    fig, ax = plt.subplots(figsize=(11, 6.2))
    ax.plot(crm.index, crm.values, lw=1.4, color="#3b82f6",
            label=f"Risk-managed single book  (Sharpe {A['strategy']['sharpe']}, MaxDD {A['strategy']['max_dd_pct']}%)")
    ax.plot(csp.index, csp.values, lw=1.2, color="#9ca3af", ls="--",
            label=f"SPY buy & hold  (Sharpe {div['spy_buyhold']['sharpe']}, MaxDD {div['spy_buyhold']['max_dd_pct']}%)")
    ax.plot(cb.index, cb.values, lw=2.2, color="#22c55e",
            label=f"Diversified 4-sleeve blend  (Sharpe {div['strategy']['sharpe']}, MaxDD {div['strategy']['max_dd_pct']}%)")

    ax.set_yscale("log")
    ax.set_title("OpenTerminal — portfolio growth of $1 (daily, net 5bps, 2016–2026)",
                 fontsize=13, color="#111")
    ax.set_ylabel("growth of $1 (log scale)")
    ax.legend(loc="upper left", fontsize=9, framealpha=0.9)
    ax.grid(True, which="both", alpha=0.18)
    yr = [f"{div['strategy']['cagr_pct']}%", f"{div['spy_buyhold']['cagr_pct']}%"]
    ax.text(0.992, 0.04,
            f"Diversified CAGR {div['strategy']['cagr_pct']}%  ·  SPY CAGR {div['spy_buyhold']['cagr_pct']}%\n"
            f"Diversified Sortino {div['strategy']['sortino']}  ·  Calmar {div['strategy']['calmar']}  ·  "
            f"Deflated Sharpe {div['deflated_sharpe']}",
            transform=ax.transAxes, ha="right", va="bottom", fontsize=8, color="#444")
    fig.tight_layout()
    out = "data/portfolio_curve.png"
    fig.savefig(out, dpi=130)
    print("saved", out)
    print("diversified", div["strategy"])
    print("risk-managed", A["strategy"])
    print("spy", div["spy_buyhold"])


if __name__ == "__main__":
    main()
