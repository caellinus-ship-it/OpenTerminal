"""Monthly-returns seasonality from daily bars.

Builds a year x month grid of % returns (first->last close within each month),
plus the average return and positive-month frequency per calendar month. Surfaces
historical seasonal tendencies (e.g. 'Sell in May', 'Santa rally').
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict

import yfinance as yf

from app.cache.store import memory

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def seasonality(symbol: str) -> dict:
    symbol = symbol.upper()
    key = f"seasonality:{symbol}"

    def produce() -> dict:
        # Use a long window (15y) so monthly stats have real samples.
        df = yf.Ticker(symbol).history(period="15y", interval="1d", auto_adjust=False)
        if df is None or len(df) < 60:
            return {"symbol": symbol, "error": "not enough history"}

        # group closes by (year, month), keep first & last close of each month
        by_ym: dict[tuple[int, int], list[tuple[int, float]]] = defaultdict(list)
        for idx, row in df.iterrows():
            ts = int(idx.timestamp())
            d = dt.datetime.utcfromtimestamp(ts)
            by_ym[(d.year, d.month)].append((ts, float(row["Close"])))

        monthly: dict[tuple[int, int], float] = {}
        for (y, m), pts in by_ym.items():
            pts.sort()
            first, last = pts[0][1], pts[-1][1]
            if first:
                monthly[(y, m)] = round((last / first - 1) * 100, 2)

        years = sorted({y for (y, _m) in monthly})
        grid = []
        for y in years:
            row = [monthly.get((y, m + 1)) for m in range(12)]
            grid.append({"year": y, "returns": row})

        # per-month stats across years
        stats = []
        for m in range(1, 13):
            vals = [monthly[(y, m)] for y in years if (y, m) in monthly]
            if vals:
                avg = round(sum(vals) / len(vals), 2)
                pos = round(sum(1 for v in vals if v > 0) / len(vals) * 100, 0)
            else:
                avg, pos = None, None
            stats.append({"month": MONTHS[m - 1], "avg_return": avg,
                          "positive_pct": pos, "samples": len(vals)})

        return {"symbol": symbol, "months": MONTHS, "years": years,
                "grid": grid, "monthly_stats": stats,
                "source": "yfinance daily closes"}

    return memory.cached(key, 3600, produce)
