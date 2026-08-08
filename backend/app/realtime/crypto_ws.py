"""Real-time crypto fan-out.

Bridges Coinbase's public WebSocket feed to browser clients connected to our
own /ws/crypto endpoint. One upstream connection per process, fanned out to N
frontend subscribers. True real-time, no key required -> badge LIVE.
"""
from __future__ import annotations

import asyncio
import json
import ssl
import contextlib

import certifi
import websockets

_COINBASE_WS = "wss://ws-feed.exchange.coinbase.com"
# macOS Python.framework ships without a CA bundle; use certifi (as httpx does).
_SSL_CTX = ssl.create_default_context(cafile=certifi.where())


def _product(symbol: str) -> str:
    s = symbol.upper().replace("/", "-")
    if "-" in s:
        return s
    if s.endswith("USD") and len(s) > 3:
        return f"{s[:-3]}-USD"
    return f"{s}-USD"


class CryptoHub:
    """Maintains the upstream Coinbase WS and broadcasts ticker messages."""

    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue] = set()
        self._products: set[str] = set()
        self._task: asyncio.Task | None = None
        self._lock = asyncio.Lock()

    async def subscribe(self, products: list[str]) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=200)
        async with self._lock:
            self._subscribers.add(q)
            self._products.update(_product(p) for p in products)
            if self._task is None or self._task.done():
                self._task = asyncio.create_task(self._run())
        return q

    async def unsubscribe(self, q: asyncio.Queue) -> None:
        async with self._lock:
            self._subscribers.discard(q)
            if not self._subscribers and self._task:
                self._task.cancel()
                self._task = None

    async def _run(self) -> None:
        sub_msg = {
            "type": "subscribe",
            "product_ids": sorted(self._products),
            "channels": ["ticker"],
        }
        while True:
            try:
                async with websockets.connect(_COINBASE_WS, ping_interval=20, ssl=_SSL_CTX) as ws:
                    await ws.send(json.dumps(sub_msg))
                    async for raw in ws:
                        msg = json.loads(raw)
                        if msg.get("type") != "ticker":
                            continue
                        price = float(msg["price"]) if msg.get("price") else None
                        open_24h = float(msg["open_24h"]) if msg.get("open_24h") else None
                        change_pct = (
                            (price - open_24h) / open_24h * 100
                            if (price and open_24h) else None
                        )
                        payload = {
                            "symbol": msg.get("product_id"),
                            "price": price,
                            "open_24h": open_24h,
                            "change_pct": change_pct,
                            "best_bid": float(msg["best_bid"]) if msg.get("best_bid") else None,
                            "best_ask": float(msg["best_ask"]) if msg.get("best_ask") else None,
                            "volume_24h": float(msg["volume_24h"]) if msg.get("volume_24h") else None,
                            "time": msg.get("time"),
                            "freshness": "LIVE",
                        }
                        for q in list(self._subscribers):
                            with contextlib.suppress(asyncio.QueueFull):
                                q.put_nowait(payload)
            except asyncio.CancelledError:
                raise
            except Exception:
                await asyncio.sleep(2)  # reconnect with backoff


hub = CryptoHub()
