"""Does sector/beta-neutralisation or ensembling actually improve the model?

Compares, out-of-sample and net of costs, the linear/GBT/ensemble signals raw vs
sector+beta-neutralised. Keeps the metrics honest: rank IC, decile spread,
long-only Sharpe/CAGR/MaxDD, and the Deflated Sharpe of the long-short book.
"""
import numpy as np
import pandas as pd

from app.providers.universe import load_panel, load_sectors
from app.providers import xsection, model, validation

np.seterr(all="ignore")
H = 42
N_TRIALS = 45


def main():
    close, volume = load_panel("10y")
    sectors = load_sectors()
    reg = close["SPY"] / close["SPY"].rolling(200).mean() - 1
    feats = xsection.feature_panel(close, volume)
    beta = feats["beta_60"]
    fwd = close.shift(-H) / close - 1

    lin, _ = xsection.composite_scores(feats, fwd, drop=xsection._ROBUST_DROP)
    gbt = model.walkforward_scores(close, volume, horizon=H)
    ens = xsection.ensemble(lin, gbt)

    variants = {
        "linear": lin,
        "gbt": gbt,
        "ensemble": ens,
        "linear+neut": xsection.neutralize(lin, beta=beta, sector_map=sectors),
        "gbt+neut": xsection.neutralize(gbt, beta=beta, sector_map=sectors),
        "ensemble+neut": xsection.neutralize(ens, beta=beta, sector_map=sectors),
    }

    ppy = 252 / H
    print(f"{'variant':<16}{'IC':>8}{'decile%':>8}{'LO_CAGR':>9}{'LO_Shrp':>8}"
          f"{'LO_DD':>7}{'LS_Shrp':>8}{'DSR':>7}{'sig':>5}")
    print("-" * 74)
    for name, sc in variants.items():
        ev = xsection.evaluate_scores(sc, close, horizon=H, regime=reg)
        bt = xsection.backtest_portfolio_stop(close, volume, horizon=H, stop=1.0,
                                              score=sc)["no_stop"]
        dsr = validation.deflated_sharpe(ev["ls_returns"], n_trials=N_TRIALS,
                                         periods_per_year=ppy)
        print(f"{name:<16}{ev['mean_rank_ic']:>8.4f}{ev['decile_spread_pct']:>8.2f}"
              f"{bt['cagr_pct']:>9.1f}{bt['sharpe']:>8.2f}{bt['max_dd_pct']:>7.1f}"
              f"{ev['long_short_sharpe']:>8.2f}{dsr['dsr']:>7.2f}"
              f"{'✓' if dsr['significant'] else '✗':>5}")

    # show what the top picks look like with vs without neutralisation
    print("\ntop-8 picks today:")
    for name in ("linear", "linear+neut", "ensemble+neut"):
        sc = variants[name]
        last = sc.dropna(how="all").iloc[-1].dropna().sort_values(ascending=False)
        picks = list(last.index[:8])
        secs = [sectors.get(p, "?")[:4] for p in picks]
        print(f"  {name:<16} {', '.join(f'{p}({s})' for p, s in zip(picks, secs))}")
    spy = xsection.backtest_portfolio_stop(close, volume, horizon=H, stop=1.0)["spy_buyhold"]
    print(f"\nSPY buy&hold: CAGR {spy['cagr_pct']}%  Sharpe {spy['sharpe']}  MaxDD {spy['max_dd_pct']}%")


if __name__ == "__main__":
    main()
