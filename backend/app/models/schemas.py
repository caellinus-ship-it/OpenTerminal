"""Pydantic schemas shared across routers. Freshness is first-class everywhere."""
from __future__ import annotations

from enum import Enum
from typing import Any
from pydantic import BaseModel


class Freshness(str, Enum):
    LIVE = "LIVE"
    DELAYED_15M = "~15m DELAYED"
    EOD = "EOD"
    IEX = "IEX-only (~2-5% vol)"
    UNKNOWN = "UNKNOWN"


class Quote(BaseModel):
    symbol: str
    price: float | None = None
    change: float | None = None
    change_pct: float | None = None
    prev_close: float | None = None
    open: float | None = None
    day_high: float | None = None
    day_low: float | None = None
    volume: float | None = None
    bid: float | None = None
    ask: float | None = None
    currency: str = "USD"
    source: str = ""
    freshness: Freshness = Freshness.UNKNOWN
    asof: str | None = None


class Bar(BaseModel):
    time: int      # unix seconds (Lightweight Charts expects this)
    open: float
    high: float
    low: float
    close: float
    volume: float | None = None


class BarSet(BaseModel):
    symbol: str
    interval: str
    bars: list[Bar]
    source: str = ""
    freshness: Freshness = Freshness.UNKNOWN


class Overview(BaseModel):
    symbol: str
    name: str | None = None
    asset_type: str | None = None
    exchange: str | None = None
    sector: str | None = None
    industry: str | None = None
    description: str | None = None
    market_cap: float | None = None
    pe_ratio: float | None = None
    eps: float | None = None
    dividend_yield: float | None = None
    beta: float | None = None
    week52_high: float | None = None
    week52_low: float | None = None
    avg_volume: float | None = None
    next_earnings: str | None = None
    website: str | None = None
    source: str = ""
    freshness: Freshness = Freshness.UNKNOWN


class SeriesPoint(BaseModel):
    time: str
    value: float


class MacroSeries(BaseModel):
    series_id: str
    title: str
    units: str | None = None
    points: list[SeriesPoint]
    source: str = "FRED"
    freshness: Freshness = Freshness.EOD


class NewsItem(BaseModel):
    title: str
    source: str
    url: str
    published: str | None = None
    summary: str | None = None
    tickers: list[str] = []
    sentiment: float | None = None       # lexicon score in [-1, 1]; see providers/sentiment.py
    sentiment_hits: int | None = None    # n matched terms — confidence for the score


class Position(BaseModel):
    symbol: str
    qty: float
    avg_entry: float
    market_value: float | None = None
    current_price: float | None = None
    unrealized_pl: float | None = None
    unrealized_pl_pct: float | None = None


class ApiError(BaseModel):
    error: str
    detail: str | None = None
    fallback_used: bool = False


def jsonable(obj: Any) -> Any:
    return obj
