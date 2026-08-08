"""Symbol search/autocomplete.

Equities: Alpaca's full tradable US-equity asset list (symbol + name), cached.
Crypto:   Coinbase product list (USD pairs), cached.
Ranking favors exact/prefix symbol matches, then name substring matches.
"""
from __future__ import annotations

import httpx
import certifi

from app.cache.store import memory
from app.config import get_settings

_S = get_settings()


def _alpaca_headers() -> dict[str, str]:
    return {
        "APCA-API-KEY-ID": _S.alpaca_api_key or "",
        "APCA-API-SECRET-KEY": _S.alpaca_secret_key or "",
    }


def _equity_universe() -> list[dict]:
    """All tradable US equities (symbol + name). Cached 24h."""
    def produce() -> list[dict]:
        if not _S.has_alpaca:
            return []
        url = f"{_S.alpaca_base_url}/v2/assets"
        with httpx.Client(timeout=15.0, verify=certifi.where()) as c:
            r = c.get(url, headers=_alpaca_headers(),
                      params={"status": "active", "asset_class": "us_equity"})
            r.raise_for_status()
            assets = r.json()
        return [
            {"symbol": a["symbol"], "name": a.get("name", ""),
             "exchange": a.get("exchange", "")}
            for a in assets if a.get("tradable")
        ]
    return memory.cached("search:equities", 86400, produce)


def _crypto_universe() -> list[dict]:
    """Coinbase USD spot products. Cached 24h."""
    def produce() -> list[dict]:
        with httpx.Client(timeout=10.0, verify=certifi.where()) as c:
            r = c.get("https://api.exchange.coinbase.com/products")
            r.raise_for_status()
            prods = r.json()
        out = []
        for p in prods:
            if p.get("quote_currency") == "USD" and p.get("status") == "online":
                out.append({"symbol": p["id"], "name": p.get("base_currency", ""),
                            "exchange": "Coinbase"})
        return out
    return memory.cached("search:crypto", 86400, produce)


def _rank(rows: list[dict], q: str, limit: int) -> list[dict]:
    q = q.strip().upper()
    if not q:
        return []
    exact, prefix, sym_contains, name_contains = [], [], [], []
    for r in rows:
        sym = r["symbol"].upper()
        name = (r["name"] or "").upper()
        # for crypto products (BTC-USD) match the base currency too, so typing
        # "BTC" surfaces Bitcoin as an exact hit, not an obscure "BTC" ETF.
        base = sym.split("-")[0] if r.get("asset") == "crypto" else None
        if sym == q or base == q:
            exact.append(r)
        elif sym.startswith(q) or (base and base.startswith(q)):
            prefix.append(r)
        elif q in sym:
            sym_contains.append(r)
        elif q in name:
            name_contains.append(r)
    prefix.sort(key=lambda r: (len(r["symbol"]), r["symbol"]))
    ordered = exact + prefix + sym_contains + name_contains
    return ordered[:limit]


def search(q: str, asset: str = "equity", limit: int = 12) -> list[dict]:
    if asset == "crypto":
        rows = [{**r, "asset": "crypto"} for r in _crypto_universe()]
    elif asset == "all":
        # crypto first (short list, exact matches surface), then equities
        rows = ([{**r, "asset": "crypto"} for r in _crypto_universe()]
                + [{**r, "asset": "equity"} for r in _equity_universe()])
    else:
        rows = [{**r, "asset": "equity"} for r in _equity_universe()]
    return _rank(rows, q, limit)
