"""Market-wide data: movers (Alpaca), indices & commodities (yfinance)."""
from __future__ import annotations

import httpx
import yfinance as yf

from app.cache.store import memory
from app.config import get_settings

_S = get_settings()


def _headers() -> dict:
    return {"APCA-API-KEY-ID": _S.alpaca_api_key or "",
            "APCA-API-SECRET-KEY": _S.alpaca_secret_key or ""}


def movers() -> dict:
    def produce() -> dict:
        if not _S.has_alpaca:
            return {"gainers": [], "losers": [], "most_active": []}
        base = f"{_S.alpaca_data_url}/v1beta1/screener/stocks"
        with httpx.Client(timeout=8.0) as c:
            mv = c.get(f"{base}/movers", headers=_headers(), params={"top": 20}).json()
            ma = c.get(f"{base}/most-actives", headers=_headers(), params={"top": 20}).json()

        def row(x):
            return {"symbol": x.get("symbol"), "price": x.get("price"),
                    "change": x.get("change"), "change_pct": x.get("percent_change")}
        return {
            "gainers": [row(x) for x in mv.get("gainers", [])],
            "losers": [row(x) for x in mv.get("losers", [])],
            "most_active": [{"symbol": x.get("symbol"), "volume": x.get("volume"),
                             "trades": x.get("trade_count")} for x in ma.get("most_actives", [])],
            "source": "alpaca", "freshness": "IEX-only (~2-5% vol)",
        }

    return memory.cached("movers", 30, produce)


# index / commodity symbols -> friendly names & groups
_OVERVIEW = {
    "indices": [("^GSPC", "S&P 500"), ("^IXIC", "Nasdaq"), ("^DJI", "Dow Jones"),
                ("^RUT", "Russell 2000"), ("^VIX", "VIX")],
    "commodities": [("GC=F", "Gold"), ("SI=F", "Silver"), ("CL=F", "Crude Oil"),
                    ("NG=F", "Nat Gas"), ("HG=F", "Copper"), ("ZC=F", "Corn")],
    "rates_fx": [("^TNX", "US 10Y"), ("DX-Y.NYB", "Dollar Index"),
                 ("EURUSD=X", "EUR/USD"), ("BTC-USD", "Bitcoin")],
}


def overview() -> dict:
    def produce() -> dict:
        out: dict = {"source": "yfinance"}
        for group, items in _OVERVIEW.items():
            rows = []
            for sym, name in items:
                try:
                    fi = yf.Ticker(sym).fast_info
                    price = fi.get("lastPrice")
                    prev = fi.get("previousClose")
                    chg = (price - prev) if (price and prev) else None
                    pct = (chg / prev * 100) if (chg and prev) else None
                    rows.append({"symbol": sym, "name": name, "price": price,
                                 "change": chg, "change_pct": pct})
                except Exception:
                    rows.append({"symbol": sym, "name": name, "price": None,
                                 "change": None, "change_pct": None})
            out[group] = rows
        return out

    return memory.cached("market:overview", 60, produce)
