"""Portfolio risk analytics for the Alpaca paper account.

Computes per-position weights, portfolio beta vs SPY, annualized volatility,
historical Value-at-Risk (95%), max drawdown of the blended equity curve, and
sector/position concentration (HHI). All from free daily bars + the paper book.
"""
from __future__ import annotations

import math
import statistics

from app.providers import portfolio, equities


def _daily_returns(symbol: str) -> list[float]:
    try:
        bars = equities.get_bars(symbol, "1d").bars
        closes = [b.close for b in bars][-180:]
        return [closes[i] / closes[i - 1] - 1 for i in range(1, len(closes))]
    except Exception:
        return []


def _beta(asset: list[float], market: list[float]) -> float | None:
    n = min(len(asset), len(market))
    if n < 30:
        return None
    a, m = asset[-n:], market[-n:]
    mbar = sum(m) / n
    abar = sum(a) / n
    cov = sum((a[i] - abar) * (m[i] - mbar) for i in range(n)) / n
    var = sum((m[i] - mbar) ** 2 for i in range(n)) / n
    return cov / var if var > 0 else None


def analyze() -> dict:
    positions = portfolio.get_positions()
    account = portfolio.get_account()
    if not positions:
        return {"positions": 0, "message": "No open positions in the paper account.",
                "equity": account["equity"]}

    total_mv = sum(abs(p.market_value or 0) for p in positions) or 1.0
    spy_ret = _daily_returns("SPY")

    # weighted portfolio daily return series (align by length)
    series: list[tuple[float, list[float]]] = []
    rows = []
    for p in positions:
        w = (p.market_value or 0) / total_mv
        rets = _daily_returns(p.symbol)
        beta = _beta(rets, spy_ret)
        vol = statistics.pstdev(rets[-60:]) * math.sqrt(252) * 100 if len(rets) >= 60 else None
        rows.append({
            "symbol": p.symbol, "weight_pct": round(w * 100, 2),
            "market_value": p.market_value, "unrealized_pl_pct": p.unrealized_pl_pct,
            "beta": round(beta, 2) if beta is not None else None,
            "annual_vol_pct": round(vol, 1) if vol else None,
        })
        if rets:
            series.append((w, rets))

    # blended portfolio return series
    minlen = min((len(s[1]) for s in series), default=0)
    port_rets: list[float] = []
    if minlen > 0:
        for i in range(-minlen, 0):
            port_rets.append(sum(w * r[i] for w, r in series))

    # Positions with <30 days of history (new listings, thin names) have beta=None.
    # Folding those in as beta=0 while still counting their full portfolio weight
    # silently drags the reported beta toward 0 — renormalize over just the
    # positions with an actual estimate instead.
    beta_rows = [row for row in rows if row["beta"] is not None]
    beta_weight = sum(row["weight_pct"] for row in beta_rows)
    port_beta = (sum(row["weight_pct"] * row["beta"] for row in beta_rows) / beta_weight
                 if beta_weight else None)
    port_vol = statistics.pstdev(port_rets) * math.sqrt(252) * 100 if len(port_rets) >= 30 else None
    var95 = (statistics.quantiles(port_rets, n=20)[0] * 100) if len(port_rets) >= 20 else None

    # max drawdown of blended cumulative curve
    max_dd = 0.0
    if port_rets:
        cum = 1.0
        peak = 1.0
        for r in port_rets:
            cum *= (1 + r)
            peak = max(peak, cum)
            max_dd = max(max_dd, (peak - cum) / peak)

    # concentration (Herfindahl-Hirschman Index on weights)
    hhi = sum((row["weight_pct"] / 100) ** 2 for row in rows)

    rows.sort(key=lambda r: -(r["weight_pct"]))
    return {
        "positions": len(positions),
        "equity": account["equity"],
        "cash_pct": round(account["cash"] / account["equity"] * 100, 1) if account["equity"] else None,
        "portfolio_beta": round(port_beta, 2) if port_beta is not None else None,
        "annual_vol_pct": round(port_vol, 1) if port_vol else None,
        "var_95_daily_pct": round(var95, 2) if var95 is not None else None,
        "max_drawdown_pct": round(max_dd * 100, 1),
        "concentration_hhi": round(hhi, 3),
        "concentration_label": ("High" if hhi > 0.25 else "Moderate" if hhi > 0.15 else "Diversified"),
        "holdings": rows,
        "source": "OpenTerminal risk · daily bars vs SPY",
    }
