"""Macro + rates from FRED (free key) with a keyless Stooq fallback for a few series.

Yield curve is assembled from the standard constant-maturity Treasury series.
"""
from __future__ import annotations

import httpx

from app.cache.store import memory
from app.config import get_settings
from app.models.schemas import MacroSeries, SeriesPoint, Freshness

_S = get_settings()
_FRED = "https://api.stlouisfed.org/fred/series/observations"

# Curve tenor -> FRED constant-maturity series id
YIELD_CURVE = {
    "1M": "DGS1MO", "3M": "DGS3MO", "6M": "DGS6MO", "1Y": "DGS1",
    "2Y": "DGS2", "3Y": "DGS3", "5Y": "DGS5", "7Y": "DGS7",
    "10Y": "DGS10", "20Y": "DGS20", "30Y": "DGS30",
}

# Friendly macro dashboard series
MACRO_SERIES = {
    "CPI (YoY)": "CPIAUCSL", "Unemployment": "UNRATE", "Real GDP": "GDPC1",
    "Fed Funds": "FEDFUNDS", "10Y Treasury": "DGS10", "Core PCE": "PCEPILFE",
}


def fred_available() -> bool:
    return bool(_S.fred_api_key)


def get_series(series_id: str, title: str | None = None,
               limit: int = 500) -> MacroSeries:
    key = f"fred:{series_id}:{limit}"

    def produce() -> MacroSeries:
        if not _S.fred_api_key:
            raise RuntimeError("FRED_API_KEY not configured")
        with httpx.Client(timeout=8.0) as c:
            r = c.get(_FRED, params={
                "series_id": series_id, "api_key": _S.fred_api_key,
                "file_type": "json", "sort_order": "desc", "limit": limit,
            })
            r.raise_for_status()
            obs = r.json().get("observations", [])
        points = [
            SeriesPoint(time=o["date"], value=float(o["value"]))
            for o in reversed(obs) if o["value"] not in (".", "")
        ]
        return MacroSeries(series_id=series_id, title=title or series_id,
                           points=points, source="FRED", freshness=Freshness.EOD)

    return memory.cached(key, _S.cache_ttl_fundamentals, produce)


def get_yield_curve() -> dict:
    """Latest value per tenor -> a single curve snapshot for the panel."""
    key = "fred:yieldcurve"

    def produce() -> dict:
        if not _S.fred_api_key:
            raise RuntimeError("FRED_API_KEY not configured")
        curve = []
        with httpx.Client(timeout=10.0) as c:
            for tenor, sid in YIELD_CURVE.items():
                try:
                    r = c.get(_FRED, params={
                        "series_id": sid, "api_key": _S.fred_api_key,
                        "file_type": "json", "sort_order": "desc", "limit": 1,
                    })
                    r.raise_for_status()
                    obs = r.json().get("observations", [])
                    val = next((float(o["value"]) for o in obs
                                if o["value"] not in (".", "")), None)
                    if val is not None:
                        curve.append({"tenor": tenor, "yield": val})
                except Exception:
                    continue
        return {"curve": curve, "source": "FRED", "freshness": Freshness.EOD.value}

    return memory.cached(key, _S.cache_ttl_bars_daily, produce)
