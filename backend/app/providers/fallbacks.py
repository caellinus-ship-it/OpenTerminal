"""Optional keyed quote fallbacks: Finnhub and Tiingo.

DATA_SOURCES.md has listed both as "keys worth adding" since the first build,
but nothing ever called them — so when yfinance broke (it's an unofficial
scraper and the documented weak link), the quote chain had nowhere left to go.
These slot in behind Alpaca and yfinance.

Both are inert without a key: `*_quote` returns None immediately if the key
isn't in .env, so the chain behaves exactly as before for anyone who hasn't
added one. Nothing here raises — a dead provider must fall through to the next
link, not break the panel.

Get the free keys:
  FINNHUB_API_KEY  https://finnhub.io      (60 req/min free)
  TIINGO_API_KEY   https://www.tiingo.com  (~1000 req/day free)
"""
from __future__ import annotations

import datetime as dt

import httpx
import certifi

from app.config import get_settings
from app.models.schemas import Quote, Freshness

_S = get_settings()
_TIMEOUT = 6.0


def _client() -> httpx.Client:
    return httpx.Client(timeout=_TIMEOUT, verify=certifi.where())


def finnhub_quote(symbol: str) -> Quote | None:
    """Finnhub /quote. Real-time-ish on the free tier for US equities."""
    if not _S.finnhub_api_key:
        return None
    try:
        with _client() as c:
            r = c.get("https://finnhub.io/api/v1/quote",
                      params={"symbol": symbol, "token": _S.finnhub_api_key})
            r.raise_for_status()
            d = r.json()
    except Exception:
        return None
    price = d.get("c")
    # Finnhub returns c=0 for unknown/unsupported symbols rather than erroring
    if not price:
        return None
    prev = d.get("pc") or None
    ts = d.get("t")
    return Quote(
        symbol=symbol, price=price, prev_close=prev,
        change=d.get("d"), change_pct=d.get("dp"),
        open=d.get("o") or None, day_high=d.get("h") or None,
        day_low=d.get("l") or None,
        source="finnhub", freshness=Freshness.DELAYED_15M,
        asof=(dt.datetime.utcfromtimestamp(ts).isoformat() if ts else None),
    )


def tiingo_quote(symbol: str) -> Quote | None:
    """Tiingo IEX endpoint. Clean data; free tier is generous but daily-capped."""
    if not _S.tiingo_api_key:
        return None
    try:
        with _client() as c:
            r = c.get("https://api.tiingo.com/iex/",
                      params={"tickers": symbol, "token": _S.tiingo_api_key})
            r.raise_for_status()
            rows = r.json()
    except Exception:
        return None
    if not isinstance(rows, list) or not rows:
        return None
    d = rows[0] or {}
    price = d.get("last") or d.get("tngoLast")
    if not price:
        return None
    prev = d.get("prevClose") or None
    change = (price - prev) if prev else None
    change_pct = (change / prev * 100) if (change is not None and prev) else None
    return Quote(
        symbol=symbol, price=price, prev_close=prev,
        change=change, change_pct=change_pct,
        open=d.get("open") or None, day_high=d.get("high") or None,
        day_low=d.get("low") or None, volume=d.get("volume") or None,
        bid=d.get("bidPrice") or None, ask=d.get("askPrice") or None,
        source="tiingo", freshness=Freshness.IEX,
        asof=d.get("timestamp"),
    )


def chain_quote(symbol: str) -> Quote | None:
    """First keyed fallback that yields a real price, or None if neither is
    configured / neither responds."""
    for fn in (finnhub_quote, tiingo_quote):
        q = fn(symbol)
        if q and q.price:
            return q
    return None


def available() -> dict[str, bool]:
    return {"finnhub": bool(_S.finnhub_api_key), "tiingo": bool(_S.tiingo_api_key)}
