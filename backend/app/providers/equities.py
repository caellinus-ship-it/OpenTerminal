"""US equities & ETFs.

Primary live source: Alpaca IEX (real keys in .env) -> badge IEX-only.
Fallback / fundamentals / history: yfinance -> badge EOD or ~15m DELAYED.
"""
from __future__ import annotations

import datetime as dt
from typing import Any

import httpx
import yfinance as yf

from app.config import get_settings
from app.cache.store import memory
from app.models.schemas import Quote, Bar, BarSet, Overview, Freshness
from app.providers import fallbacks

_S = get_settings()

# yfinance interval -> (yf period, our normalized interval label)
_INTERVAL_MAP = {
    "1m": ("5d", "1m"),
    "5m": ("1mo", "5m"),
    "15m": ("1mo", "15m"),
    "1h": ("3mo", "1h"),
    "1d": ("2y", "1d"),
    "1wk": ("10y", "1wk"),
}


def _alpaca_headers() -> dict[str, str]:
    return {
        "APCA-API-KEY-ID": _S.alpaca_api_key or "",
        "APCA-API-SECRET-KEY": _S.alpaca_secret_key or "",
    }


def _alpaca_quote(symbol: str) -> Quote | None:
    """Latest IEX trade/quote from Alpaca's free data feed."""
    if not _S.has_alpaca:
        return None
    url = f"{_S.alpaca_data_url}/v2/stocks/{symbol}/snapshot"
    try:
        with httpx.Client(timeout=6.0) as c:
            r = c.get(url, headers=_alpaca_headers(), params={"feed": "iex"})
            r.raise_for_status()
            snap = r.json()
    except Exception:
        return None

    trade = snap.get("latestTrade") or {}
    daily = snap.get("dailyBar") or {}
    prev = snap.get("prevDailyBar") or {}
    quote = snap.get("latestQuote") or {}
    price = trade.get("p") or daily.get("c")
    prev_close = prev.get("c")
    change = (price - prev_close) if (price and prev_close) else None
    change_pct = (change / prev_close * 100) if (change and prev_close) else None
    if price is None:
        return None
    return Quote(
        symbol=symbol, price=price, prev_close=prev_close,
        change=change, change_pct=change_pct,
        open=daily.get("o"), day_high=daily.get("h"), day_low=daily.get("l"),
        volume=daily.get("v"), bid=quote.get("bp"), ask=quote.get("ap"),
        source="alpaca", freshness=Freshness.IEX,
        asof=trade.get("t") or daily.get("t"),
    )


def _yf_quote(symbol: str) -> Quote:
    t = yf.Ticker(symbol)
    fi = getattr(t, "fast_info", {}) or {}
    price = fi.get("lastPrice")
    prev_close = fi.get("previousClose")
    change = (price - prev_close) if (price and prev_close) else None
    change_pct = (change / prev_close * 100) if (change and prev_close) else None
    return Quote(
        symbol=symbol, price=price, prev_close=prev_close,
        change=change, change_pct=change_pct,
        open=fi.get("open"), day_high=fi.get("dayHigh"), day_low=fi.get("dayLow"),
        volume=fi.get("lastVolume"),
        currency=fi.get("currency") or "USD",
        source="yfinance", freshness=Freshness.DELAYED_15M,
        asof=dt.datetime.utcnow().isoformat(),
    )


def get_quote(symbol: str) -> Quote:
    symbol = symbol.upper()
    key = f"eq:quote:{symbol}"

    def produce() -> Quote:
        # Alpaca (IEX, real-time) -> yfinance -> keyed fallbacks. yfinance is an
        # unofficial scraper and the documented weak link; before the fallbacks
        # existed the chain simply ended there and the panel showed a blank price.
        q = _alpaca_quote(symbol)
        if q and q.price:
            return q
        yq = _yf_quote(symbol)
        if yq and yq.price:
            return yq
        return fallbacks.chain_quote(symbol) or yq

    return memory.cached(key, _S.cache_ttl_quote, produce)


def get_bars(symbol: str, interval: str = "1d") -> BarSet:
    symbol = symbol.upper()
    period, norm = _INTERVAL_MAP.get(interval, _INTERVAL_MAP["1d"])
    ttl = (_S.cache_ttl_bars_daily if norm in ("1d", "1wk")
           else _S.cache_ttl_bars_intraday)
    key = f"eq:bars:{symbol}:{norm}"

    def produce() -> BarSet:
        t = yf.Ticker(symbol)
        df = t.history(period=period, interval=norm, auto_adjust=False)
        bars: list[Bar] = []
        for idx, row in df.iterrows():
            bars.append(Bar(
                time=int(idx.timestamp()),
                open=float(row["Open"]), high=float(row["High"]),
                low=float(row["Low"]), close=float(row["Close"]),
                volume=float(row["Volume"]) if "Volume" in row else None,
            ))
        fresh = Freshness.EOD if norm in ("1d", "1wk") else Freshness.DELAYED_15M
        return BarSet(symbol=symbol, interval=norm, bars=bars,
                      source="yfinance", freshness=fresh)

    return memory.cached(key, ttl, produce)


def get_overview(symbol: str) -> Overview:
    symbol = symbol.upper()
    key = f"eq:overview:{symbol}"

    def produce() -> Overview:
        t = yf.Ticker(symbol)
        info: dict[str, Any] = {}
        try:
            info = t.info or {}
        except Exception:
            info = {}
        return Overview(
            symbol=symbol,
            name=info.get("longName") or info.get("shortName"),
            asset_type=info.get("quoteType"),
            exchange=info.get("exchange"),
            sector=info.get("sector"),
            industry=info.get("industry"),
            description=info.get("longBusinessSummary"),
            market_cap=info.get("marketCap"),
            pe_ratio=info.get("trailingPE"),
            eps=info.get("trailingEps"),
            dividend_yield=info.get("dividendYield"),
            beta=info.get("beta"),
            week52_high=info.get("fiftyTwoWeekHigh"),
            week52_low=info.get("fiftyTwoWeekLow"),
            avg_volume=info.get("averageVolume"),
            website=info.get("website"),
            source="yfinance", freshness=Freshness.EOD,
        )

    return memory.cached(key, _S.cache_ttl_fundamentals, produce)


def get_orderbook(symbol: str) -> dict:
    """Top-of-book (NBBO from IEX) for one stock. Free tier = level-1 only:
    Alpaca gives best bid/ask + sizes, not a deep ladder."""
    symbol = symbol.upper()

    def produce() -> dict:
        if not _S.has_alpaca:
            return {"symbol": symbol, "error": "Alpaca not configured", "levels": []}
        url = f"{_S.alpaca_data_url}/v2/stocks/{symbol}/snapshot"
        with httpx.Client(timeout=6.0) as c:
            r = c.get(url, headers=_alpaca_headers(), params={"feed": "iex"})
            r.raise_for_status()
            snap = r.json()
        q = snap.get("latestQuote") or {}
        bid, ask = q.get("bp"), q.get("ap")
        bsize, asize = q.get("bs"), q.get("as")
        spread = (ask - bid) if (bid and ask) else None
        return {
            "symbol": symbol, "asset": "equity",
            "bid": bid, "bid_size": bsize, "ask": ask, "ask_size": asize,
            "spread": spread,
            "spread_pct": round(spread / bid * 100, 4) if (spread and bid) else None,
            "asof": q.get("t"),
            "source": "alpaca", "freshness": Freshness.IEX.value,
        }

    return memory.cached(f"eq:book:{symbol}", _S.cache_ttl_quote, produce)


def book_summary(symbols: list[str]) -> dict:
    """Best bid/ask/spread for many stocks at once via Alpaca multi-snapshot."""
    symbols = [s.upper() for s in symbols][:30]
    key = f"eq:booksum:{','.join(sorted(symbols))}"

    def produce() -> dict:
        if not _S.has_alpaca or not symbols:
            return {"rows": [], "source": "alpaca", "freshness": Freshness.IEX.value}
        url = f"{_S.alpaca_data_url}/v2/stocks/snapshots"
        with httpx.Client(timeout=8.0) as c:
            r = c.get(url, headers=_alpaca_headers(),
                      params={"symbols": ",".join(symbols), "feed": "iex"})
            r.raise_for_status()
            data = r.json()
        rows = []
        for sym, snap in data.items():
            q = (snap or {}).get("latestQuote") or {}
            bid, ask = q.get("bp"), q.get("ap")
            spread = (ask - bid) if (bid and ask) else None
            rows.append({
                "symbol": sym, "bid": bid, "bid_size": q.get("bs"),
                "ask": ask, "ask_size": q.get("as"),
                "mid": round((bid + ask) / 2, 4) if (bid and ask) else None,
                "spread": spread,
                "spread_pct": round(spread / bid * 100, 4) if (spread and bid) else None,
            })
        rows.sort(key=lambda r: r["symbol"])
        return {"rows": rows, "source": "alpaca", "freshness": Freshness.IEX.value}

    return memory.cached(key, _S.cache_ttl_quote, produce)
