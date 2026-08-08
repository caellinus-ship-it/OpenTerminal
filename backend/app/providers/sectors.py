"""Sector performance heatmap via the SPDR sector ETFs (free, yfinance/Alpaca).

Returns % change per sector plus a multi-horizon momentum read (1d/1w/1m) so the
frontend can render a market-breadth heatmap.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import yfinance as yf

from app.cache.store import memory
from app.providers import equities

# SPDR sector ETFs -> friendly sector names
SECTOR_ETFS = {
    "XLK": "Technology", "XLF": "Financials", "XLV": "Health Care",
    "XLY": "Consumer Disc.", "XLP": "Consumer Staples", "XLE": "Energy",
    "XLI": "Industrials", "XLB": "Materials", "XLU": "Utilities",
    "XLRE": "Real Estate", "XLC": "Communication", "SPY": "S&P 500",
}


def _row(symbol: str) -> dict | None:
    try:
        q = equities.get_quote(symbol)
        closes = [b.close for b in equities.get_bars(symbol, "1d").bars]
        price = q.price or (closes[-1] if closes else None)
        if price is None:
            return None

        def chg(n: int) -> float | None:
            if len(closes) > n:
                return round((price / closes[-1 - n] - 1) * 100, 2)
            return None

        return {
            "symbol": symbol, "sector": SECTOR_ETFS[symbol], "price": price,
            "change_1d": q.change_pct if q.change_pct is not None else chg(1),
            "change_1w": chg(5), "change_1m": chg(21), "change_3m": chg(63),
        }
    except Exception:
        return None


def heatmap() -> dict:
    def produce() -> dict:
        with ThreadPoolExecutor(max_workers=8) as ex:
            rows = [r for r in ex.map(_row, SECTOR_ETFS.keys()) if r]
        # sectors first (exclude SPY benchmark from the grid, keep separately)
        benchmark = next((r for r in rows if r["symbol"] == "SPY"), None)
        sectors = [r for r in rows if r["symbol"] != "SPY"]
        sectors.sort(key=lambda r: (r.get("change_1d") is None, -(r.get("change_1d") or 0)))
        return {"sectors": sectors, "benchmark": benchmark,
                "source": "SPDR sector ETFs", "freshness": "IEX-only (~2-5% vol)"}

    return memory.cached("sectors:heatmap", 60, produce)
