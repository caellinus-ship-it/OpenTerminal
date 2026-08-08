"""Dividend history & income analytics from yfinance.

Returns the dividend payment history, trailing-12-month total, current yield,
payout cadence, and simple year-over-year growth — for income-focused research.
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict

import yfinance as yf

from app.cache.store import memory


def dividends(symbol: str) -> dict:
    symbol = symbol.upper()
    key = f"div:{symbol}"

    def produce() -> dict:
        t = yf.Ticker(symbol)
        ser = t.dividends  # pandas Series indexed by date
        if ser is None or len(ser) == 0:
            return {"symbol": symbol, "pays_dividend": False, "history": []}

        history = [{"date": idx.date().isoformat(), "amount": round(float(v), 4)}
                   for idx, v in ser.items()]
        history.sort(key=lambda x: x["date"])

        # trailing 12 months
        cutoff = (dt.date.today() - dt.timedelta(days=365)).isoformat()
        ttm = round(sum(h["amount"] for h in history if h["date"] >= cutoff), 4)

        # per-year totals for growth
        by_year: dict[int, float] = defaultdict(float)
        for h in history:
            by_year[int(h["date"][:4])] += h["amount"]
        years = sorted(by_year)
        annual = [{"year": y, "total": round(by_year[y], 4)} for y in years]
        # YoY growth from the last two *complete* years (drop the current,
        # still-partial calendar year so the figure isn't understated).
        this_year = dt.date.today().year
        complete = [y for y in years if y < this_year]
        growth = None
        if len(complete) >= 2 and by_year[complete[-2]] > 0:
            prev, last = complete[-2], complete[-1]
            growth = round((by_year[last] / by_year[prev] - 1) * 100, 1)

        fi = getattr(t, "fast_info", {}) or {}
        price = fi.get("lastPrice")
        fwd_yield = round(ttm / price * 100, 2) if (price and ttm) else None

        # cadence from average gap between recent payments
        recent = [dt.date.fromisoformat(h["date"]) for h in history[-6:]]
        cadence = "—"
        if len(recent) >= 2:
            gaps = [(recent[i] - recent[i - 1]).days for i in range(1, len(recent))]
            avg = sum(gaps) / len(gaps)
            cadence = ("Monthly" if avg < 45 else "Quarterly" if avg < 135
                       else "Semi-annual" if avg < 270 else "Annual")

        return {
            "symbol": symbol, "pays_dividend": True, "price": price,
            "ttm_dividend": ttm, "forward_yield_pct": fwd_yield,
            "cadence": cadence, "annual_growth_pct": growth,
            "last_payment": history[-1], "annual": annual[-12:],
            "history": history[-24:], "source": "yfinance",
        }

    return memory.cached(key, 86400, produce)
