"""Crypto — strongest free real-time class.

REST snapshots + history from Coinbase Exchange public API (no key, true real-time).
WebSocket streaming lives in app.realtime.crypto_ws.
"""
from __future__ import annotations

import httpx

from app.cache.store import memory
from app.config import get_settings
from app.models.schemas import Quote, Bar, BarSet, Freshness

_S = get_settings()
_BASE = "https://api.exchange.coinbase.com"

# Coinbase granularities (seconds) for candles
_GRAN = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "6h": 21600, "1d": 86400}


def _product(symbol: str) -> str:
    """BTC -> BTC-USD ; BTC-USD stays as-is ; BTCUSD -> BTC-USD."""
    s = symbol.upper().replace("/", "-")
    if "-" in s:
        return s
    if s.endswith("USD") and len(s) > 3:
        return f"{s[:-3]}-USD"
    return f"{s}-USD"


def get_quote(symbol: str) -> Quote:
    product = _product(symbol)
    key = f"cx:quote:{product}"

    def produce() -> Quote:
        with httpx.Client(timeout=6.0) as c:
            tk = c.get(f"{_BASE}/products/{product}/ticker"); tk.raise_for_status()
            t = tk.json()
            st = c.get(f"{_BASE}/products/{product}/stats"); st.raise_for_status()
            s = st.json()
        if "price" not in t:
            # Coinbase 200s an error payload (e.g. {"message": "..."}) for a bad/
            # delisted product instead of a real ticker — fail with a clear message
            # rather than a bare KeyError, so the TTL cache can fall back to stale.
            raise RuntimeError(t.get("message") or f"no ticker for {product}")
        price = float(t["price"])
        open_ = float(s.get("open", 0)) or None
        change = (price - open_) if open_ else None
        change_pct = (change / open_ * 100) if (change and open_) else None
        return Quote(
            symbol=product, price=price, open=open_, prev_close=open_,
            change=change, change_pct=change_pct,
            day_high=float(s["high"]) if s.get("high") else None,
            day_low=float(s["low"]) if s.get("low") else None,
            volume=float(s["volume"]) if s.get("volume") else None,
            bid=float(t["bid"]) if t.get("bid") else None,
            ask=float(t["ask"]) if t.get("ask") else None,
            source="coinbase", freshness=Freshness.LIVE, asof=t.get("time"),
        )

    return memory.cached(key, _S.cache_ttl_quote, produce)


def get_bars(symbol: str, interval: str = "1h") -> BarSet:
    product = _product(symbol)
    gran = _GRAN.get(interval, 3600)
    key = f"cx:bars:{product}:{interval}"

    def produce() -> BarSet:
        with httpx.Client(timeout=8.0) as c:
            r = c.get(f"{_BASE}/products/{product}/candles",
                      params={"granularity": gran})
            r.raise_for_status()
            rows = r.json()  # [time, low, high, open, close, volume], newest first
        bars = [
            Bar(time=int(row[0]), low=row[1], high=row[2],
                open=row[3], close=row[4], volume=row[5])
            for row in sorted(rows, key=lambda x: x[0])
        ]
        return BarSet(symbol=product, interval=interval, bars=bars,
                      source="coinbase", freshness=Freshness.LIVE)

    return memory.cached(key, _S.cache_ttl_bars_intraday, produce)


def get_orderbook(symbol: str, level: int = 2) -> dict:
    product = _product(symbol)
    key = f"cx:book:{product}:{level}"

    def produce() -> dict:
        with httpx.Client(timeout=6.0) as c:
            r = c.get(f"{_BASE}/products/{product}/book", params={"level": level})
            r.raise_for_status()
            b = r.json()
        bids = [[float(p), float(s)] for p, s, *_ in b.get("bids", [])][:30]
        asks = [[float(p), float(s)] for p, s, *_ in b.get("asks", [])][:30]
        best_bid = bids[0][0] if bids else None
        best_ask = asks[0][0] if asks else None
        spread = (best_ask - best_bid) if (best_bid and best_ask) else None
        return {
            "symbol": product, "bids": bids, "asks": asks,
            "best_bid": best_bid, "best_ask": best_ask, "spread": spread,
            "spread_pct": round(spread / best_bid * 100, 4) if (spread and best_bid) else None,
            "bid_depth": round(sum(s for _, s in bids), 4),
            "ask_depth": round(sum(s for _, s in asks), 4),
            "source": "coinbase", "freshness": Freshness.LIVE.value,
        }

    return memory.cached(key, 2, produce)


def _book_row(symbol: str, client: httpx.Client) -> dict | None:
    product = _product(symbol)
    try:
        r = client.get(f"{_BASE}/products/{product}/book", params={"level": 1})
        r.raise_for_status()
        b = r.json()
        bid = b.get("bids", [[None, None]])[0]
        ask = b.get("asks", [[None, None]])[0]
        bp = float(bid[0]) if bid[0] else None
        ap = float(ask[0]) if ask[0] else None
        spread = (ap - bp) if (bp and ap) else None
        return {
            "symbol": product,
            "bid": bp, "bid_size": float(bid[1]) if bid[1] else None,
            "ask": ap, "ask_size": float(ask[1]) if ask[1] else None,
            "mid": round((bp + ap) / 2, 6) if (bp and ap) else None,
            "spread": spread,
            "spread_pct": round(spread / bp * 100, 4) if (spread and bp) else None,
        }
    except Exception:
        return None


def book_summary(symbols: list[str]) -> dict:
    """Best bid/ask/spread for many coins at once — a global order-book view."""
    from concurrent.futures import ThreadPoolExecutor
    key = f"cx:booksum:{','.join(sorted(symbols))}"

    def produce() -> dict:
        with httpx.Client(timeout=6.0) as c:
            with ThreadPoolExecutor(max_workers=8) as ex:
                rows = list(ex.map(lambda s: _book_row(s, c), symbols))
        return {"rows": [r for r in rows if r], "source": "coinbase",
                "freshness": Freshness.LIVE.value}

    # TTL sits just under the panel's 6s poll so consecutive polls hit cache
    # instead of re-fanning out one Coinbase call per coin in the watchlist.
    return memory.cached(key, 5, produce)
