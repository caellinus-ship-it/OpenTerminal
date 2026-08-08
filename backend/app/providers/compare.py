"""Multi-symbol comparison: daily closes rebased to 100 at the start of the window.

Lets the UI overlay relative performance ("who outperformed") on one axis, plus
each symbol's total return over the window.
"""
from __future__ import annotations

from app.cache.store import memory
from app.providers import equities


def compare(symbols: list[str], lookback: int = 180) -> dict:
    symbols = [s.upper() for s in symbols][:8]
    key = f"compare:{','.join(symbols)}:{lookback}"

    def produce() -> dict:
        series = []
        for s in symbols:
            try:
                bars = equities.get_bars(s, "1d").bars[-lookback:]
                if len(bars) < 2:
                    continue
                base = bars[0].close
                if not base:
                    continue
                points = [{"time": b.time, "value": round(b.close / base * 100, 2)} for b in bars]
                total_return = round((bars[-1].close / base - 1) * 100, 2)
                series.append({"symbol": s, "points": points,
                               "total_return_pct": total_return})
            except Exception:
                continue
        series.sort(key=lambda x: -x["total_return_pct"])
        return {"symbols": [s["symbol"] for s in series], "series": series,
                "lookback": lookback, "rebased_to": 100,
                "source": "yfinance daily closes"}

    return memory.cached(key, 300, produce)
