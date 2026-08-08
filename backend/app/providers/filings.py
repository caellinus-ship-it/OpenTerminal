"""SEC EDGAR filings — free, authoritative. Maps ticker->CIK, lists recent filings."""
from __future__ import annotations

import httpx

from app.cache.store import memory

_UA = {"User-Agent": "OpenTerminal personal-research contact@example.com"}
_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"


def _cik_map() -> dict[str, str]:
    def produce() -> dict[str, str]:
        with httpx.Client(timeout=10.0, headers=_UA) as c:
            r = c.get(_TICKERS_URL)
            r.raise_for_status()
            data = r.json()
        return {row["ticker"].upper(): str(row["cik_str"]).zfill(10)
                for row in data.values()}

    return memory.cached("sec:cikmap", 86400, produce)


def get_filings(symbol: str, limit: int = 30) -> dict:
    symbol = symbol.upper()
    key = f"sec:filings:{symbol}:{limit}"

    def produce() -> dict:
        cik = _cik_map().get(symbol)
        if not cik:
            return {"symbol": symbol, "cik": None, "filings": []}
        with httpx.Client(timeout=10.0, headers=_UA) as c:
            r = c.get(f"https://data.sec.gov/submissions/CIK{cik}.json")
            r.raise_for_status()
            data = r.json()
        recent = data.get("filings", {}).get("recent", {})
        forms = recent.get("form", [])
        dates = recent.get("filingDate", [])
        accns = recent.get("accessionNumber", [])
        docs = recent.get("primaryDocument", [])
        out = []
        for i in range(min(limit, len(forms))):
            accn = accns[i].replace("-", "")
            out.append({
                "form": forms[i], "date": dates[i],
                "url": f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accn}/{docs[i]}",
            })
        return {"symbol": symbol, "cik": cik,
                "name": data.get("name"), "filings": out}

    return memory.cached(key, 3600, produce)
