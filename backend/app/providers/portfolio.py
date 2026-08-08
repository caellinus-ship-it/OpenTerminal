"""Alpaca paper account sync — positions, account P&L. Paper endpoint only."""
from __future__ import annotations

import httpx

from app.cache.store import memory
from app.config import get_settings
from app.models.schemas import Position

_S = get_settings()
# Reads go through the TTL cache so a transient Alpaca blip serves the last-known
# account/positions snapshot instead of 502ing the panel (the degrade-gracefully
# principle every other provider follows — see DATA_SOURCES.md). Order-mutating
# calls (submit/cancel/close) are never cached — those must always hit the API.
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


_CRYPTO_BASES = {
    "BTC", "ETH", "SOL", "XRP", "DOGE", "ADA", "AVAX", "LINK", "DOT", "MATIC",
    "LTC", "BCH", "ATOM", "UNI", "AAVE", "MKR", "SHIB", "PEPE", "USDC", "USDT",
    "SUSHI", "YFI", "GRT", "CRV", "XTZ", "BAT",
}


def _normalize_symbol(symbol: str) -> tuple[str, bool]:
    """Return (alpaca_symbol, is_crypto). Crypto uses 'BTC/USD'; stocks stay as-is."""
    s = symbol.upper().replace("-", "/")
    if "/" in s:
        return s, True
    if s in _CRYPTO_BASES:
        return f"{s}/USD", True
    if s.endswith("USD") and s[:-3] in _CRYPTO_BASES:
        return f"{s[:-3]}/USD", True
    return s, False


def submit_order(symbol: str, side: str, qty: float | None = None,
                 notional: float | None = None, order_type: str = "market",
                 limit_price: float | None = None, time_in_force: str = "day") -> dict:
    """Submit to the PAPER endpoint only (paper enforced by base_url + .env).

    Works for stocks and crypto (auto-detected). Size by share `qty` or dollar
    `notional`. Crypto requires GTC time-in-force."""
    if not _S.alpaca_paper:
        raise RuntimeError("live trading disabled — paper only")
    alpaca_sym, is_crypto = _normalize_symbol(symbol)
    tif = "gtc" if is_crypto else time_in_force
    body: dict = {
        "symbol": alpaca_sym, "side": side,
        "type": order_type, "time_in_force": tif,
    }
    if notional is not None and qty is None:
        body["notional"] = str(notional)       # dollar amount
    else:
        body["qty"] = str(qty)                  # shares / coins
    if order_type == "limit" and limit_price is not None:
        body["limit_price"] = str(limit_price)
    with httpx.Client(timeout=8.0) as c:
        r = c.post(f"{_S.alpaca_base_url}/v2/orders", headers=_headers(), json=body)
        if r.status_code >= 400:
            raise RuntimeError(r.json().get("message", r.text))
        o = r.json()
    return {"id": o["id"], "symbol": o["symbol"], "side": o["side"],
            "qty": o.get("qty"), "notional": o.get("notional"),
            "status": o["status"], "type": o["type"]}


def cancel_order(order_id: str) -> dict:
    with httpx.Client(timeout=6.0) as c:
        r = c.delete(f"{_S.alpaca_base_url}/v2/orders/{order_id}", headers=_headers())
        r.raise_for_status()
    return {"id": order_id, "cancelled": True}


def close_position(symbol: str, percentage: float | None = None) -> dict:
    """Close a position (fully, or a percentage) via a market order."""
    if not _S.alpaca_paper:
        raise RuntimeError("live trading disabled — paper only")
    params = {}
    if percentage is not None:
        params["percentage"] = str(percentage)
    from urllib.parse import quote
    # crypto position symbols may contain a slash (BTC/USD) — URL-encode the path
    path_sym = quote(symbol.upper(), safe="")
    with httpx.Client(timeout=8.0) as c:
        r = c.delete(f"{_S.alpaca_base_url}/v2/positions/{path_sym}",
                     headers=_headers(), params=params)
        if r.status_code >= 400:
            raise RuntimeError(r.json().get("message", r.text))
        o = r.json()
    return {"symbol": symbol.upper(), "closing": True, "order_id": o.get("id"),
            "status": o.get("status")}


def close_all_positions() -> dict:
    with httpx.Client(timeout=10.0) as c:
        r = c.delete(f"{_S.alpaca_base_url}/v2/positions",
                     headers=_headers(), params={"cancel_orders": "true"})
        if r.status_code >= 400:
            raise RuntimeError(r.text)
    return {"closing_all": True}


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
