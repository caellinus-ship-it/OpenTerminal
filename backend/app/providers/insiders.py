"""Insider trading (SEC Form 4) via yfinance's parsed feed.

Recent insider transactions, a 6-month buy/sell summary, and the top insider
roster. Useful sentiment signal — heavy insider buying is a notable tell.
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


def _classify(text: str) -> str:
    t = (text or "").lower()
    if "purchase" in t or "buy" in t or "acqui" in t:
        return "buy"
    if "sale" in t or "sold" in t or "sell" in t:
        return "sell"
    return "other"


def insiders(symbol: str) -> dict:
    symbol = symbol.upper()
    key = f"insiders:{symbol}"

    def produce() -> dict:
        t = yf.Ticker(symbol)

        # recent transactions
        txns = []
        try:
            df = t.insider_transactions
            if df is not None and len(df):
                for _, r in df.head(30).iterrows():
                    text = str(r.get("Text", "") or "")
                    txns.append({
                        "insider": str(r.get("Insider", "") or ""),
                        "position": str(r.get("Position", "") or ""),
                        "shares": _f(r.get("Shares")),
                        "value": _f(r.get("Value")),
                        "date": str(r.get("Start Date", "") or "")[:10],
                        "text": text[:80],
                        "type": _classify(text),
                    })
        except Exception:
            pass

        # 6-month buy/sell summary
        summary = {}
        try:
            sp = t.insider_purchases
            if sp is not None and len(sp):
                col = sp.columns[0]
                for _, r in sp.iterrows():
                    label = str(r.get(col, ""))
                    summary[label] = {"shares": _f(r.get("Shares")), "trans": _f(r.get("Trans"))}
        except Exception:
            pass

        # roster
        roster = []
        try:
            rs = t.insider_roster_holders
            if rs is not None and len(rs):
                for _, r in rs.head(12).iterrows():
                    roster.append({
                        "name": str(r.get("Name", "") or ""),
                        "position": str(r.get("Position", "") or ""),
                        "recent": str(r.get("Most Recent Transaction", "") or ""),
                        "date": str(r.get("Latest Transaction Date", "") or "")[:10],
                        "shares_owned": _f(r.get("Shares Owned Directly")),
                    })
        except Exception:
            pass

        # net sentiment from recent txns
        buys = sum(1 for x in txns if x["type"] == "buy")
        sells = sum(1 for x in txns if x["type"] == "sell")
        sentiment = ("Bullish" if buys > sells * 1.3 else
                     "Bearish" if sells > buys * 1.3 else "Neutral")

        return {
            "symbol": symbol, "transactions": txns, "summary": summary,
            "roster": roster, "recent_buys": buys, "recent_sells": sells,
            "sentiment": sentiment, "source": "SEC Form 4 (via yfinance)",
        }

    return memory.cached(key, 3600, produce)
