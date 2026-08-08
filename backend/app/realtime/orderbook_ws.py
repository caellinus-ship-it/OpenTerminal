"""Live streaming order book via Coinbase `level2_batch` (unauthenticated).

Maintains the full bid/ask book in memory from the snapshot + incremental
l2update messages, and fans out the top-N levels to connected clients in real
time. This is a genuine live order book — continuously updated, not polled.
"""
from __future__ import annotations

import asyncio
import json
import ssl
import time
import contextlib
from collections import deque

import certifi
import websockets

_SSL = ssl.create_default_context(cafile=certifi.where())
_WS = "wss://ws-feed.exchange.coinbase.com"
_DEPTH = 40            # levels per side sent to clients
_PUSH_HZ = 5           # max book pushes/sec per product


def _product(symbol: str) -> str:
    s = symbol.upper().replace("/", "-")
    if "-" in s:
        return s
    if s.endswith("USD") and len(s) > 3:
        return f"{s[:-3]}-USD"
    return f"{s}-USD"


class OrderBookHub:
    """One upstream level2_batch connection; maintains books for all subscribed
    products and pushes top-N depth to per-product subscribers."""

    def __init__(self) -> None:
        # product -> set of subscriber queues
        self._subs: dict[str, set[asyncio.Queue]] = {}
        # product -> {"bids": {price:size}, "asks": {price:size}}
        self._books: dict[str, dict[str, dict[float, float]]] = {}
        # product -> recent order-book changes (newest first) "as they happen"
        self._recent: dict[str, deque] = {}
        self._last_push: dict[str, float] = {}
        self._task: asyncio.Task | None = None
        self._ws = None
        self._lock = asyncio.Lock()

    async def subscribe(self, symbol: str) -> tuple[str, asyncio.Queue]:
        product = _product(symbol)
        q: asyncio.Queue = asyncio.Queue(maxsize=50)
        async with self._lock:
            new = product not in self._subs
            self._subs.setdefault(product, set()).add(q)
            if self._task is None or self._task.done():
                self._task = asyncio.create_task(self._run())
            elif new and self._ws is not None:
                # add product to the live subscription
                with contextlib.suppress(Exception):
                    await self._ws.send(json.dumps({
                        "type": "subscribe", "product_ids": [product],
                        "channels": ["level2_batch"]}))
        return product, q

    async def unsubscribe(self, product: str, q: asyncio.Queue) -> None:
        async with self._lock:
            subs = self._subs.get(product)
            if subs:
                subs.discard(q)
                if not subs:
                    del self._subs[product]
                    self._books.pop(product, None)
                    self._recent.pop(product, None)
                    if self._ws is not None:
                        with contextlib.suppress(Exception):
                            await self._ws.send(json.dumps({
                                "type": "unsubscribe", "product_ids": [product],
                                "channels": ["level2_batch"]}))
            if not self._subs and self._task:
                self._task.cancel()
                self._task = None

    def _top(self, product: str) -> dict:
        book = self._books.get(product, {"bids": {}, "asks": {}})
        bids = sorted(book["bids"].items(), key=lambda x: -x[0])[:_DEPTH]
        asks = sorted(book["asks"].items(), key=lambda x: x[0])[:_DEPTH]
        bb = bids[0][0] if bids else None
        ba = asks[0][0] if asks else None
        spread = (ba - bb) if (bb and ba) else None
        return {
            "symbol": product,
            "bids": [[p, s] for p, s in bids],
            "asks": [[p, s] for p, s in asks],
            "best_bid": bb, "best_ask": ba, "spread": spread,
            "spread_pct": round(spread / bb * 100, 4) if (spread and bb) else None,
            # recent order-book changes, newest first ("as they happen")
            "changes": list(self._recent.get(product, ())),
            "freshness": "LIVE",
        }

    async def _push(self, product: str) -> None:
        now = time.time()
        if now - self._last_push.get(product, 0) < 1 / _PUSH_HZ:
            return
        self._last_push[product] = now
        snap = self._top(product)
        for q in list(self._subs.get(product, ())):
            with contextlib.suppress(asyncio.QueueFull):
                q.put_nowait(snap)

    async def _run(self) -> None:
        while True:
            try:
                products = list(self._subs.keys())
                if not products:
                    return
                async with websockets.connect(_WS, ssl=_SSL, ping_interval=20,
                                               max_size=None) as ws:
                    self._ws = ws
                    await ws.send(json.dumps({
                        "type": "subscribe", "product_ids": products,
                        "channels": ["level2_batch"]}))
                    async for raw in ws:
                        m = json.loads(raw)
                        t = m.get("type")
                        prod = m.get("product_id")
                        if t == "snapshot":
                            self._books[prod] = {
                                "bids": {float(p): float(s) for p, s in m.get("bids", [])},
                                "asks": {float(p): float(s) for p, s in m.get("asks", [])},
                            }
                            await self._push(prod)
                        elif t == "l2update":
                            book = self._books.setdefault(prod, {"bids": {}, "asks": {}})
                            recent = self._recent.setdefault(prod, deque(maxlen=80))
                            ts = m.get("time", "")
                            for side, price, size in m.get("changes", []):
                                p, s = float(price), float(size)
                                side_book = book["bids"] if side == "buy" else book["asks"]
                                if s == 0:
                                    side_book.pop(p, None)
                                    action = "pull"        # order removed/filled
                                else:
                                    side_book[p] = s
                                    action = "add"         # order placed/resized
                                # log meaningful changes near the top of book
                                recent.appendleft({"side": "buy" if side == "buy" else "sell",
                                                   "price": p, "size": s, "action": action, "time": ts})
                            await self._push(prod)
            except asyncio.CancelledError:
                self._ws = None
                raise
            except Exception:
                self._ws = None
                await asyncio.sleep(2)


hub = OrderBookHub()
