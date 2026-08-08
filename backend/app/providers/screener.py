"""Equity screener over a curated free universe.

Uses cached overview/quote data (yfinance) so repeated screens are cheap. The
universe is a static large-cap sample; the filtering engine is generic so the
universe can grow without code changes.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from app.cache.store import memory
from app.providers import equities

# Curated liquid universe (sectors spread). Extend freely.
UNIVERSE = [
    # Mega-cap tech / communication
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "GOOG", "META", "TSLA", "AVGO", "AMD",
    "NFLX", "ORCL", "CRM", "ADBE", "INTC", "QCOM", "CSCO", "TXN", "IBM", "NOW",
    "INTU", "AMAT", "MU", "LRCX", "ADI", "PANW", "SNPS", "CDNS", "KLAC", "MRVL",
    "PLTR", "SNOW", "UBER", "ABNB", "SHOP", "SQ", "PYPL", "COIN", "DELL", "HPQ",
    # Financials
    "JPM", "BAC", "WFC", "GS", "MS", "C", "V", "MA", "AXP", "BLK", "SCHW", "SPGI",
    "BX", "KKR", "PNC", "USB", "TFC", "COF", "CB", "PGR", "MET",
    # Health care
    "UNH", "JNJ", "LLY", "PFE", "MRK", "ABBV", "TMO", "ABT", "DHR", "BMY", "AMGN",
    "GILD", "CVS", "CI", "ISRG", "MDT", "VRTX", "REGN", "HUM",
    # Energy
    "XOM", "CVX", "COP", "SLB", "EOG", "MPC", "PSX", "OXY", "WMB", "KMI",
    # Consumer
    "WMT", "COST", "HD", "LOW", "TGT", "MCD", "SBUX", "NKE", "PG", "KO", "PEP",
    "MDLZ", "CL", "EL", "PM", "MO", "BKNG", "CMG", "DPZ", "YUM",
    # Industrials / materials
    "BA", "CAT", "GE", "UPS", "HON", "RTX", "LMT", "DE", "MMM", "UNP", "FDX",
    "EMR", "ETN", "GD", "NOC", "LIN", "APD", "SHW", "FCX", "NUE",
    # Communication / media / telecom
    "DIS", "CMCSA", "T", "VZ", "TMUS", "WBD", "EA", "TTWO",
    # Auto / misc / utilities / REITs
    "F", "GM", "RIVN", "LCID", "NEE", "DUK", "SO", "AMT", "PLD", "O", "SPG",
    # Popular ETFs
    "SPY", "QQQ", "DIA", "IWM", "VTI", "VOO", "ARKK", "SMH", "XLF", "XLE",
    "XLK", "GLD", "SLV", "TLT", "HYG", "EEM", "EFA", "VNQ",
]


def _snapshot(symbol: str) -> dict | None:
    try:
        ov = equities.get_overview(symbol)
        q = equities.get_quote(symbol)
        return {
            "symbol": symbol, "name": ov.name, "sector": ov.sector,
            "price": q.price, "change_pct": q.change_pct,
            "market_cap": ov.market_cap, "pe_ratio": ov.pe_ratio,
            "dividend_yield": (ov.dividend_yield * 100) if ov.dividend_yield else None,
            "beta": ov.beta,
        }
    except Exception:
        return None


def _universe_snapshots() -> list[dict]:
    def produce() -> list[dict]:
        with ThreadPoolExecutor(max_workers=8) as ex:
            rows = list(ex.map(_snapshot, UNIVERSE))
        return [r for r in rows if r]

    return memory.cached("screener:snapshots", 900, produce)


def _passes(row: dict, f: dict) -> bool:
    def ok(key, lo, hi):
        v = row.get(key)
        if v is None:
            return False
        if lo is not None and v < lo:
            return False
        if hi is not None and v > hi:
            return False
        return True

    if f.get("sector") and (row.get("sector") or "") != f["sector"]:
        return False
    if (f.get("mcap_min") or f.get("mcap_max")) and not ok("market_cap", f.get("mcap_min"), f.get("mcap_max")):
        return False
    if (f.get("pe_min") or f.get("pe_max")) and not ok("pe_ratio", f.get("pe_min"), f.get("pe_max")):
        return False
    if f.get("div_min") and not ok("dividend_yield", f.get("div_min"), None):
        return False
    if (f.get("chg_min") is not None or f.get("chg_max") is not None) and not ok("change_pct", f.get("chg_min"), f.get("chg_max")):
        return False
    return True


def screen(filters: dict, sort_by: str = "market_cap", desc: bool = True) -> dict:
    rows = [r for r in _universe_snapshots() if _passes(r, filters)]
    rows.sort(key=lambda r: (r.get(sort_by) is None, r.get(sort_by) or 0), reverse=desc)
    sectors = sorted({r["sector"] for r in _universe_snapshots() if r.get("sector")})
    return {"count": len(rows), "results": rows, "sectors": sectors,
            "universe_size": len(UNIVERSE)}
