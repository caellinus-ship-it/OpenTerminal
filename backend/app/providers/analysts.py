"""Analyst ratings & price targets via yfinance.

Consensus recommendation, mean/high/low price targets vs current price (implied
upside), the buy/hold/sell distribution, and recent upgrade/downgrade actions.
"""
from __future__ import annotations

import math

import yfinance as yf

from app.cache.store import memory


def _f(v):
    try:
        f = float(v)
        return None if math.isnan(f) else f
    except (TypeError, ValueError):
        return None


def analysts(symbol: str) -> dict:
    symbol = symbol.upper()
    key = f"analysts:{symbol}"

    def produce() -> dict:
        t = yf.Ticker(symbol)
        info = {}
        try:
            info = t.info or {}
        except Exception:
            info = {}

        price = _f(info.get("currentPrice"))
        target_mean = _f(info.get("targetMeanPrice"))
        upside = round((target_mean / price - 1) * 100, 1) if (price and target_mean) else None

        # rating distribution (latest period)
        dist = {}
        try:
            rec = t.recommendations
            if rec is not None and len(rec):
                row = rec.iloc[0]
                dist = {
                    "strong_buy": int(row.get("strongBuy", 0) or 0),
                    "buy": int(row.get("buy", 0) or 0),
                    "hold": int(row.get("hold", 0) or 0),
                    "sell": int(row.get("sell", 0) or 0),
                    "strong_sell": int(row.get("strongSell", 0) or 0),
                }
        except Exception:
            pass

        # recent upgrade/downgrade actions
        actions = []
        try:
            ud = t.upgrades_downgrades
            if ud is not None and len(ud):
                for idx, r in ud.head(12).iterrows():
                    actions.append({
                        "date": str(idx)[:10],
                        "firm": str(r.get("Firm", "") or ""),
                        "to_grade": str(r.get("ToGrade", "") or ""),
                        "from_grade": str(r.get("FromGrade", "") or ""),
                        "action": str(r.get("Action", "") or ""),
                        "target": _f(r.get("currentPriceTarget")),
                        "prior_target": _f(r.get("priorPriceTarget")),
                    })
        except Exception:
            pass

        return {
            "symbol": symbol, "price": price,
            "recommendation": info.get("recommendationKey"),
            "recommendation_mean": _f(info.get("recommendationMean")),
            "num_analysts": info.get("numberOfAnalystOpinions"),
            "target_mean": target_mean, "target_high": _f(info.get("targetHighPrice")),
            "target_low": _f(info.get("targetLowPrice")),
            "target_median": _f(info.get("targetMedianPrice")),
            "implied_upside_pct": upside,
            "distribution": dist, "actions": actions,
            "source": "yfinance (analyst consensus)",
        }

    return memory.cached(key, 3600, produce)
