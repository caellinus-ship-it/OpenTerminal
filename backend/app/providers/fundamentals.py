"""Financial statements from yfinance: income statement, balance sheet, cash flow."""
from __future__ import annotations

import math
import yfinance as yf

from app.cache.store import memory
from app.config import get_settings

_S = get_settings()


def _clean(v) -> float | None:
    try:
        f = float(v)
        return None if math.isnan(f) else f
    except (TypeError, ValueError):
        return None


def _frame_to_rows(df) -> dict:
    """DataFrame (rows=line items, cols=periods) -> {periods, rows:[{label, values}]}."""
    if df is None or df.empty:
        return {"periods": [], "rows": []}
    periods = [str(c)[:10] for c in df.columns]
    rows = []
    for label, series in df.iterrows():
        rows.append({
            "label": str(label),
            "values": [_clean(series[c]) for c in df.columns],
        })
    return {"periods": periods, "rows": rows}


def get_statements(symbol: str) -> dict:
    symbol = symbol.upper()
    key = f"fund:stmts:{symbol}"

    def produce() -> dict:
        t = yf.Ticker(symbol)
        return {
            "symbol": symbol,
            "income": _frame_to_rows(t.income_stmt),
            "balance": _frame_to_rows(t.balance_sheet),
            "cashflow": _frame_to_rows(t.cashflow),
            "source": "yfinance",
            "freshness": "EOD",
        }

    return memory.cached(key, _S.cache_ttl_fundamentals, produce)
