"""Crypto perpetual-futures funding rates via OKX public API (free, no key).

Funding rate is the periodic payment between longs and shorts on perps — a key
sentiment gauge. Positive = longs pay shorts (bullish crowding); negative = shorts
pay longs. OKX funds every 8h, so annualized = rate * 3 * 365.
"""
from __future__ import annotations

import httpx
import certifi

from app.cache.store import memory

_BASE = "https://www.okx.com"
COINS = ["BTC", "ETH", "SOL", "XRP", "DOGE", "BNB", "ADA", "AVAX",
         "LINK", "DOT", "LTC", "MATIC", "UNI", "ATOM", "APT", "NEAR"]


def _inst(coin: str) -> str:
    return f"{coin.upper()}-USDT-SWAP"


def _client() -> httpx.Client:
    return httpx.Client(timeout=8.0, verify=certifi.where())


def _one(coin: str, client: httpx.Client) -> dict | None:
    inst = _inst(coin)
    try:
        fr = client.get(f"{_BASE}/api/v5/public/funding-rate", params={"instId": inst}).json()
        tk = client.get(f"{_BASE}/api/v5/market/ticker", params={"instId": inst}).json()
        f = (fr.get("data") or [{}])[0]
        t = (tk.get("data") or [{}])[0]
        rate = float(f["fundingRate"]) if f.get("fundingRate") else None
        if rate is None:
            return None
        return {
            "coin": coin.upper(), "inst": inst,
            "funding_rate": round(rate * 100, 4),               # % per 8h
            "annualized_pct": round(rate * 3 * 365 * 100, 2),   # annualized %
            "next_funding_time": int(f["nextFundingTime"]) if f.get("nextFundingTime") else None,
            "price": float(t["last"]) if t.get("last") else None,
            "volume_24h": float(t["volCcy24h"]) if t.get("volCcy24h") else None,
        }
    except Exception:
        return None


def rates() -> dict:
    def produce() -> dict:
        with _client() as c:
            rows = [r for r in (_one(coin, c) for coin in COINS) if r]
        rows.sort(key=lambda r: -(r["annualized_pct"] or 0))
        avg = round(sum(r["annualized_pct"] for r in rows) / len(rows), 2) if rows else None
        return {"rates": rows, "avg_annualized_pct": avg,
                "source": "OKX perpetual swaps", "freshness": "LIVE"}

    return memory.cached("funding:rates", 60, produce)


def history(coin: str, limit: int = 60) -> dict:
    inst = _inst(coin)
    key = f"funding:hist:{inst}:{limit}"

    def produce() -> dict:
        with _client() as c:
            r = c.get(f"{_BASE}/api/v5/public/funding-rate-history",
                      params={"instId": inst, "limit": limit}).json()
        pts = [{"time": int(d["fundingTime"]) // 1000,
                "value": round(float(d["realizedRate"]) * 100, 4)}
               for d in reversed(r.get("data", [])) if d.get("realizedRate")]
        return {"coin": coin.upper(), "inst": inst, "points": pts,
                "source": "OKX", "freshness": "LIVE"}

    return memory.cached(key, 300, produce)
