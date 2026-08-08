"""Forex via yfinance ('EURUSD=X'). Free FX is delayed/EOD — labeled honestly."""
from __future__ import annotations

import yfinance as yf

from app.cache.store import memory
from app.config import get_settings
from app.models.schemas import Quote, Bar, BarSet, Freshness

_S = get_settings()

MAJORS = ["EURUSD", "USDJPY", "GBPUSD", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD"]
CROSSES = ["EURGBP", "EURJPY", "GBPJPY", "EURCHF", "AUDJPY"]


def _yf_pair(pair: str) -> str:
    return f"{pair.upper().replace('/', '').replace('=X', '')}=X"


def get_quote(pair: str) -> Quote:
    sym = _yf_pair(pair)
    key = f"fx:quote:{sym}"

    def produce() -> Quote:
        t = yf.Ticker(sym)
        fi = getattr(t, "fast_info", {}) or {}
        price = fi.get("lastPrice")
        prev = fi.get("previousClose")
        chg = (price - prev) if (price and prev) else None
        pct = (chg / prev * 100) if (chg and prev) else None
        return Quote(
            symbol=pair.upper().replace("=X", ""), price=price, prev_close=prev,
            change=chg, change_pct=pct, day_high=fi.get("dayHigh"),
            day_low=fi.get("dayLow"), source="yfinance",
            freshness=Freshness.DELAYED_15M,
        )

    return memory.cached(key, 60, produce)


def get_grid() -> list[Quote]:
    out: list[Quote] = []
    for p in MAJORS + CROSSES:
        try:
            out.append(get_quote(p))
        except Exception:
            continue
    return out


def get_bars(pair: str, interval: str = "1d") -> BarSet:
    sym = _yf_pair(pair)
    period = {"1h": "1mo", "1d": "1y", "1wk": "5y"}.get(interval, "1y")
    key = f"fx:bars:{sym}:{interval}"

    def produce() -> BarSet:
        df = yf.Ticker(sym).history(period=period, interval=interval)
        bars = [
            Bar(time=int(idx.timestamp()), open=float(r["Open"]),
                high=float(r["High"]), low=float(r["Low"]), close=float(r["Close"]))
            for idx, r in df.iterrows()
        ]
        return BarSet(symbol=pair.upper(), interval=interval, bars=bars,
                      source="yfinance", freshness=Freshness.DELAYED_15M)

    return memory.cached(key, _S.cache_ttl_bars_intraday, produce)
