"""Price alerts engine.

SQLite-backed alert store + a background asyncio task that polls quotes and fires
alerts when a price crosses the threshold. Fired events are broadcast to any
connected /ws/alerts clients (the frontend raises a desktop notification).
"""
from __future__ import annotations

import asyncio
import sqlite3
import time
import contextlib
import threading
from typing import Any

from app.config import DATA_DIR
from app.providers import equities, crypto

_DB = DATA_DIR / "app.sqlite"
_lock = threading.RLock()


def _conn() -> sqlite3.Connection:
    con = sqlite3.connect(str(_DB))
    con.execute(
        """CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT NOT NULL,
            asset TEXT NOT NULL DEFAULT 'equity',
            op TEXT NOT NULL,                  -- 'above' | 'below'
            threshold REAL NOT NULL,
            note TEXT DEFAULT '',
            created REAL NOT NULL,
            triggered REAL,
            last_price REAL
        )"""
    )
    con.row_factory = sqlite3.Row
    return con


def list_alerts() -> list[dict]:
    with _lock, _conn() as con:
        return [dict(r) for r in con.execute("SELECT * FROM alerts ORDER BY id DESC")]


def add_alert(symbol: str, op: str, threshold: float,
              asset: str = "equity", note: str = "") -> dict:
    if op not in ("above", "below"):
        raise ValueError("op must be 'above' or 'below'")
    with _lock, _conn() as con:
        cur = con.execute(
            "INSERT INTO alerts(symbol,asset,op,threshold,note,created) VALUES(?,?,?,?,?,?)",
            (symbol.upper(), asset, op, float(threshold), note, time.time()),
        )
        con.commit()
        return dict(con.execute("SELECT * FROM alerts WHERE id=?", (cur.lastrowid,)).fetchone())


def remove_alert(alert_id: int) -> dict:
    with _lock, _conn() as con:
        con.execute("DELETE FROM alerts WHERE id=?", (alert_id,))
        con.commit()
    return {"id": alert_id, "deleted": True}


def _price(symbol: str, asset: str) -> float | None:
    try:
        q = crypto.get_quote(symbol) if asset == "crypto" else equities.get_quote(symbol)
        return q.price
    except Exception:
        return None


class AlertEngine:
    def __init__(self) -> None:
        self._subs: set[asyncio.Queue] = set()
        self._task: asyncio.Task | None = None

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=100)
        self._subs.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self._subs.discard(q)

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._run())

    async def _run(self) -> None:
        while True:
            try:
                await self._check_once()
            except Exception:
                pass
            await asyncio.sleep(15)

    async def _check_once(self) -> None:
        active = [a for a in list_alerts() if not a["triggered"]]
        if not active:
            return
        loop = asyncio.get_event_loop()
        for a in active:
            price = await loop.run_in_executor(None, _price, a["symbol"], a["asset"])
            if price is None:
                continue
            hit = (a["op"] == "above" and price >= a["threshold"]) or \
                  (a["op"] == "below" and price <= a["threshold"])
            with _lock, _conn() as con:
                con.execute("UPDATE alerts SET last_price=? WHERE id=?", (price, a["id"]))
                if hit:
                    con.execute("UPDATE alerts SET triggered=? WHERE id=?", (time.time(), a["id"]))
                con.commit()
            if hit:
                event = {"id": a["id"], "symbol": a["symbol"], "op": a["op"],
                         "threshold": a["threshold"], "price": price, "note": a["note"]}
                for q in list(self._subs):
                    with contextlib.suppress(asyncio.QueueFull):
                        q.put_nowait(event)


engine = AlertEngine()
