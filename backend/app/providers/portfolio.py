"""Alpaca paper account sync — positions, account P&L. Read-only.

This module observes the paper account; it cannot change it. There is no
order-submit, cancel, or position-close path anywhere in OpenTerminal — the
terminal is a research and monitoring tool, not an execution venue. Every
request below is a GET.
"""
from __future__ import annotations

import httpx

from app.cache.store import memory
from app.config import get_settings
from app.models.schemas import Position

_S = get_settings()
# Reads go through the TTL cache so a transient Alpaca blip serves the last-known
# account/positions snapshot instead of 502ing the panel (the degrade-gracefully
# principle every other provider follows — see DATA_SOURCES.md).
_READ_TTL = 10.0


def _headers() -> dict[str, str]:
    return {
        "APCA-API-KEY-ID": _S.alpaca_api_key or "",
        "APCA-API-SECRET-KEY": _S.alpaca_secret_key or "",
    }


def available() -> bool:
    return _S.has_alpaca


def get_account() -> dict:
    def produce() -> dict:
        with httpx.Client(timeout=6.0) as c:
            r = c.get(f"{_S.alpaca_base_url}/v2/account", headers=_headers())
            r.raise_for_status()
            a = r.json()
        return {
            "paper": _S.alpaca_paper,
            "equity": float(a.get("equity", 0)),
            "cash": float(a.get("cash", 0)),
            "buying_power": float(a.get("buying_power", 0)),
            "portfolio_value": float(a.get("portfolio_value", 0)),
            "last_equity": float(a.get("last_equity", 0)),
            "currency": a.get("currency", "USD"),
            "status": a.get("status"),
        }
    return memory.cached("alpaca:account", _READ_TTL, produce)


def get_orders(status: str = "all", limit: int = 50) -> list[dict]:
    def produce() -> list[dict]:
        with httpx.Client(timeout=6.0) as c:
            r = c.get(f"{_S.alpaca_base_url}/v2/orders", headers=_headers(),
                      params={"status": status, "limit": limit, "direction": "desc"})
            r.raise_for_status()
            rows = r.json()
        return [
            {"id": o["id"], "symbol": o["symbol"], "side": o["side"],
             "qty": o.get("qty"), "type": o["type"], "status": o["status"],
             "filled_avg_price": o.get("filled_avg_price"),
             "submitted_at": o.get("submitted_at"), "limit_price": o.get("limit_price")}
            for o in rows
        ]
    return memory.cached(f"alpaca:orders:{status}:{limit}", _READ_TTL, produce)


def get_positions() -> list[Position]:
    def produce() -> list[Position]:
        with httpx.Client(timeout=6.0) as c:
            r = c.get(f"{_S.alpaca_base_url}/v2/positions", headers=_headers())
            r.raise_for_status()
            rows = r.json()
        out: list[Position] = []
        for p in rows:
            out.append(Position(
                symbol=p["symbol"], qty=float(p["qty"]),
                avg_entry=float(p["avg_entry_price"]),
                market_value=float(p["market_value"]),
                current_price=float(p["current_price"]),
                unrealized_pl=float(p["unrealized_pl"]),
                unrealized_pl_pct=float(p["unrealized_plpc"]) * 100,
            ))
        return out
    return memory.cached("alpaca:positions", _READ_TTL, produce)
