"""Earnings calendar for a set of tickers via yfinance, plus next dividend dates."""
from __future__ import annotations

import datetime as dt
from concurrent.futures import ThreadPoolExecutor

import yfinance as yf

from app.cache.store import memory


def _next_earnings(symbol: str) -> dict | None:
    try:
        cal = yf.Ticker(symbol).calendar or {}
        ed = cal.get("Earnings Date")
        if isinstance(ed, list) and ed:
            ed = ed[0]
        if ed is None:
            return None
        date = ed.isoformat() if hasattr(ed, "isoformat") else str(ed)
        return {"symbol": symbol, "type": "earnings", "date": date[:10],
                "eps_estimate": cal.get("EPS Estimate")}
    except Exception:
        return None


def upcoming_earnings(symbols: list[str]) -> list[dict]:
    key = f"cal:earn:{','.join(sorted(symbols))}"

    def produce() -> list[dict]:
        with ThreadPoolExecutor(max_workers=8) as ex:
            rows = list(ex.map(_next_earnings, symbols))
        out = [r for r in rows if r and r.get("date")]
        today = dt.date.today().isoformat()
        out = [r for r in out if r["date"] >= today]
        out.sort(key=lambda r: r["date"])
        return out

    return memory.cached(key, 3600, produce)
