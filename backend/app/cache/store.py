"""Caching + rate-limit guards in front of every provider call.

Two layers:
  - In-memory TTL cache (fast, per-process) for hot quotes/bars.
  - DuckDB for durable historical bars (survives restarts, analytics-friendly).

Graceful degradation: callers fall back to a stale cached value rather than
erroring out when a provider is rate-limited or down.
"""
from __future__ import annotations

import time
import threading
from typing import Any, Callable

import duckdb

from app.config import DATA_DIR

_DB_PATH = DATA_DIR / "market.duckdb"
_lock = threading.RLock()


class TTLCache:
    """Tiny thread-safe TTL cache. Keeps the last value even after expiry so we
    can serve stale-but-labeled data when a provider fails."""

    def __init__(self) -> None:
        self._data: dict[str, tuple[float, Any]] = {}

    def get(self, key: str, ttl: float) -> Any | None:
        with _lock:
            hit = self._data.get(key)
            if hit and (time.time() - hit[0]) < ttl:
                return hit[1]
            return None

    def get_stale(self, key: str) -> Any | None:
        with _lock:
            hit = self._data.get(key)
            return hit[1] if hit else None

    def set(self, key: str, value: Any) -> None:
        with _lock:
            self._data[key] = (time.time(), value)

    def cached(self, key: str, ttl: float, producer: Callable[[], Any]) -> Any:
        """Return fresh value if within TTL; otherwise produce, falling back to
        stale on failure. Never raises if a stale value exists."""
        fresh = self.get(key, ttl)
        if fresh is not None:
            return fresh
        try:
            value = producer()
            self.set(key, value)
            return value
        except Exception:
            stale = self.get_stale(key)
            if stale is not None:
                return stale
            raise


memory = TTLCache()


class RateLimiter:
    """Simple per-provider minimum-interval gate to respect free-tier limits."""

    def __init__(self) -> None:
        self._last: dict[str, float] = {}

    def gate(self, provider: str, min_interval: float) -> None:
        with _lock:
            last = self._last.get(provider, 0.0)
            wait = min_interval - (time.time() - last)
            if wait > 0:
                time.sleep(wait)
            self._last[provider] = time.time()


rate = RateLimiter()


def _conn() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(str(_DB_PATH))
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS bars (
            symbol   VARCHAR,
            interval VARCHAR,
            t        BIGINT,
            open     DOUBLE,
            high     DOUBLE,
            low      DOUBLE,
            close    DOUBLE,
            volume   DOUBLE,
            PRIMARY KEY (symbol, interval, t)
        )
        """
    )
    return con


def store_bars(symbol: str, interval: str, bars: list[dict]) -> None:
    if not bars:
        return
    with _lock:
        con = _conn()
        try:
            con.executemany(
                "INSERT OR REPLACE INTO bars VALUES (?,?,?,?,?,?,?,?)",
                [
                    (symbol, interval, b["time"], b["open"], b["high"],
                     b["low"], b["close"], b.get("volume"))
                    for b in bars
                ],
            )
        finally:
            con.close()


def load_bars(symbol: str, interval: str, limit: int = 500) -> list[dict]:
    with _lock:
        con = _conn()
        try:
            rows = con.execute(
                "SELECT t, open, high, low, close, volume FROM bars "
                "WHERE symbol=? AND interval=? ORDER BY t DESC LIMIT ?",
                (symbol, interval, limit),
            ).fetchall()
        finally:
            con.close()
    rows.reverse()
    return [
        {"time": r[0], "open": r[1], "high": r[2],
         "low": r[3], "close": r[4], "volume": r[5]}
        for r in rows
    ]
