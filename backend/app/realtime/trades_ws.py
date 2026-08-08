"""Live market trade tape (time & sales) fan-out.

Crypto: Coinbase `matches` channel — real trades with a true buy/sell side.
Equity: Alpaca IEX stream — trades + quotes; aggressor side is inferred from the
        prevailing quote midpoint (labeled approximate).

Both feed a single /ws/tape endpoint so the frontend shows one merged tape that
can be filtered to a single symbol.
"""
from __future__ import annotations

import asyncio
import json
import ssl
import contextlib

import certifi
import websockets

from app.config import get_settings

_S = get_settings()
_SSL = ssl.create_default_context(cafile=certifi.where())
_COINBASE_WS = "wss://ws-feed.exchange.coinbase.com"
_ALPACA_WS = "wss://stream.data.alpaca.markets/v2/iex"


def _broadcast(subs: set[asyncio.Queue], payload: dict) -> None:
    for q in list(subs):
        with contextlib.suppress(asyncio.QueueFull):
            q.put_nowait(payload)


class CryptoTradesHub:
    def __init__(self) -> None:
        self._subs: set[asyncio.Queue] = set()
        self._products: set[str] = set()
        self._task: asyncio.Task | None = None
        self._lock = asyncio.Lock()

    async def subscribe(self, products: list[str]) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=500)
        async with self._lock:
            self._subs.add(q)
            self._products.update(products)
            if self._task is None or self._task.done():
                self._task = asyncio.create_task(self._run())
        return q

    async def unsubscribe(self, q: asyncio.Queue) -> None:
        async with self._lock:
            self._subs.discard(q)
            if not self._subs and self._task:
                self._task.cancel()
                self._task = None

    async def _run(self) -> None:
        sub = {"type": "subscribe", "product_ids": sorted(self._products),
               "channels": ["matches"]}
        while True:
            try:
                async with websockets.connect(_COINBASE_WS, ping_interval=20, ssl=_SSL) as ws:
                    await ws.send(json.dumps(sub))
                    async for raw in ws:
                        m = json.loads(raw)
                        if m.get("type") not in ("match", "last_match"):
                            continue
                        # Coinbase 'side' is the maker side; aggressor is the opposite
                        maker = m.get("side")
                        side = "sell" if maker == "buy" else "buy"
                        _broadcast(self._subs, {
                            "asset": "crypto", "symbol": m.get("product_id"),
                            "side": side,
                            "price": float(m["price"]) if m.get("price") else None,
                            "size": float(m["size"]) if m.get("size") else None,
                            "time": m.get("time"),
                        })
            except asyncio.CancelledError:
                raise
            except Exception:
                await asyncio.sleep(2)


class EquityTradesHub:
    def __init__(self) -> None:
        self._subs: set[asyncio.Queue] = set()
        self._symbols: set[str] = set()
        self._mid: dict[str, float] = {}
        self._task: asyncio.Task | None = None
        self._lock = asyncio.Lock()

    async def subscribe(self, symbols: list[str]) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=500)
        async with self._lock:
            self._subs.add(q)
            self._symbols.update(s.upper() for s in symbols)
            if self._task is None or self._task.done():
                self._task = asyncio.create_task(self._run())
        return q

    async def unsubscribe(self, q: asyncio.Queue) -> None:
        async with self._lock:
            self._subs.discard(q)
            if not self._subs and self._task:
                self._task.cancel()
                self._task = None

    async def _run(self) -> None:
        if not _S.has_alpaca or not self._symbols:
            return
        syms = sorted(self._symbols)
        while True:
            try:
                async with websockets.connect(_ALPACA_WS, ping_interval=20, ssl=_SSL) as ws:
                    await ws.send(json.dumps({"action": "auth",
                        "key": _S.alpaca_api_key, "secret": _S.alpaca_secret_key}))
                    await ws.send(json.dumps({"action": "subscribe",
                        "trades": syms, "quotes": syms}))
                    async for raw in ws:
                        for m in json.loads(raw):
                            t = m.get("T")
                            if t == "q":
                                bp, ap = m.get("bp"), m.get("ap")
                                if bp and ap:
                                    self._mid[m["S"]] = (bp + ap) / 2
                            elif t == "t":
                                sym, price = m.get("S"), m.get("p")
                                mid = self._mid.get(sym)
                                side = ("buy" if (mid is None or price >= mid) else "sell")
                                _broadcast(self._subs, {
                                    "asset": "equity", "symbol": sym, "side": side,
                                    "price": price, "size": m.get("s"), "time": m.get("t"),
                                    "inferred": True,
                                })
            except asyncio.CancelledError:
                raise
            except Exception:
                await asyncio.sleep(3)


class OrderFlowHub:
    """Live order-flow for one+ crypto products via Coinbase `full` channel.

    Broadcasts new resting limit orders ('open') as they hit the book — the
    order book 'as it happened', in time sequence."""
    def __init__(self) -> None:
        self._subs: set[asyncio.Queue] = set()
        self._products: set[str] = set()
        self._task: asyncio.Task | None = None
        self._lock = asyncio.Lock()

    async def subscribe(self, products: list[str]) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=800)
        async with self._lock:
            self._subs.add(q)
            self._products.update(products)
            if self._task is None or self._task.done():
                self._task = asyncio.create_task(self._run())
        return q

    async def unsubscribe(self, q: asyncio.Queue) -> None:
        async with self._lock:
            self._subs.discard(q)
            if not self._subs and self._task:
                self._task.cancel()
                self._task = None

    async def _run(self) -> None:
        sub = {"type": "subscribe", "product_ids": sorted(self._products),
               "channels": ["full"]}
        while True:
            try:
                async with websockets.connect(_COINBASE_WS, ping_interval=20, ssl=_SSL) as ws:
                    await ws.send(json.dumps(sub))
                    async for raw in ws:
                        m = json.loads(raw)
                        # 'open' = a limit order that rested on the book (an
                        # order book entry appearing, in real time)
                        if m.get("type") != "open":
                            continue
                        _broadcast(self._subs, {
                            "asset": "crypto", "symbol": m.get("product_id"),
                            "side": "buy" if m.get("side") == "buy" else "sell",
                            "price": float(m["price"]) if m.get("price") else None,
                            "size": float(m["remaining_size"]) if m.get("remaining_size") else None,
                            "time": m.get("time"),
                        })
            except asyncio.CancelledError:
                raise
            except Exception:
                await asyncio.sleep(2)


crypto_trades = CryptoTradesHub()
equity_trades = EquityTradesHub()
order_flow = OrderFlowHub()
