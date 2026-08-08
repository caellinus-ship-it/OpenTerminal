"""Deep company data from yfinance: key statistics, ownership, earnings."""
from __future__ import annotations

import math
import yfinance as yf

from app.cache.store import memory

_S_TTL = 86400


def _f(v):
    try:
        x = float(v)
        return None if math.isnan(x) else x
    except (TypeError, ValueError):
        return None


def key_stats(symbol: str) -> dict:
    symbol = symbol.upper()

    def produce() -> dict:
        info = yf.Ticker(symbol).info or {}
        g = lambda k: _f(info.get(k))
        return {
            "symbol": symbol, "name": info.get("longName") or info.get("shortName"),
            "sector": info.get("sector"), "industry": info.get("industry"),
            "employees": info.get("fullTimeEmployees"), "website": info.get("website"),
            "summary": info.get("longBusinessSummary"),
            "valuation": {
                "market_cap": g("marketCap"), "enterprise_value": g("enterpriseValue"),
                "trailing_pe": g("trailingPE"), "forward_pe": g("forwardPE"),
                "peg": g("pegRatio") or g("trailingPegRatio"), "price_to_book": g("priceToBook"),
                "price_to_sales": g("priceToSalesTrailing12Months"),
                "ev_to_ebitda": g("enterpriseToEbitda"), "ev_to_revenue": g("enterpriseToRevenue"),
                "book_value": g("bookValue"),
            },
            "profitability": {
                "gross_margin": g("grossMargins"), "operating_margin": g("operatingMargins"),
                "profit_margin": g("profitMargins"), "roe": g("returnOnEquity"),
                "roa": g("returnOnAssets"), "ebitda": g("ebitda"),
                "revenue": g("totalRevenue"), "revenue_per_share": g("revenuePerShare"),
                "revenue_growth": g("revenueGrowth"), "earnings_growth": g("earningsGrowth"),
            },
            "balance": {
                "total_cash": g("totalCash"), "total_debt": g("totalDebt"),
                "debt_to_equity": g("debtToEquity"), "current_ratio": g("currentRatio"),
                "quick_ratio": g("quickRatio"), "free_cashflow": g("freeCashflow"),
                "operating_cashflow": g("operatingCashflow"),
            },
            "share_stats": {
                "shares_outstanding": g("sharesOutstanding"), "float_shares": g("floatShares"),
                "shares_short": g("sharesShort"), "short_ratio": g("shortRatio"),
                "short_pct_float": g("shortPercentOfFloat"),
                "held_pct_insiders": g("heldPercentInsiders"),
                "held_pct_institutions": g("heldPercentInstitutions"),
                "beta": g("beta"),
            },
            "dividend": {
                "rate": g("dividendRate"), "yield": g("dividendYield"),
                "payout_ratio": g("payoutRatio"), "ex_date": info.get("exDividendDate"),
            },
            "source": "yfinance",
        }

    return memory.cached(f"keystats:{symbol}", _S_TTL, produce)


def holders(symbol: str) -> dict:
    symbol = symbol.upper()

    def produce() -> dict:
        t = yf.Ticker(symbol)
        inst = []
        try:
            df = t.institutional_holders
            if df is not None and len(df):
                for _, r in df.iterrows():
                    inst.append({
                        "holder": str(r.get("Holder", "")),
                        "shares": _f(r.get("Shares")), "value": _f(r.get("Value")),
                        "pct_held": _f(r.get("pctHeld")), "pct_change": _f(r.get("pctChange")),
                        "date": str(r.get("Date Reported", ""))[:10],
                    })
        except Exception:
            pass
        funds = []
        try:
            df = t.mutualfund_holders
            if df is not None and len(df):
                for _, r in df.iterrows():
                    funds.append({"holder": str(r.get("Holder", "")), "shares": _f(r.get("Shares")),
                                  "value": _f(r.get("Value")), "pct_held": _f(r.get("pctHeld"))})
        except Exception:
            pass
        major = {}
        try:
            mh = t.major_holders
            if mh is not None and len(mh):
                d = mh.to_dict().get("Value", {})
                major = {
                    "insiders_pct": _f(d.get("insidersPercentHeld")),
                    "institutions_pct": _f(d.get("institutionsPercentHeld")),
                    "institutions_float_pct": _f(d.get("institutionsFloatPercentHeld")),
                    "institutions_count": _f(d.get("institutionsCount")),
                }
        except Exception:
            pass
        return {"symbol": symbol, "major": major, "institutional": inst[:15],
                "mutual_funds": funds[:15], "source": "yfinance (13F)"}

    return memory.cached(f"holders:{symbol}", _S_TTL, produce)


def earnings(symbol: str) -> dict:
    symbol = symbol.upper()

    def produce() -> dict:
        t = yf.Ticker(symbol)
        history = []
        try:
            df = t.earnings_history
            if df is not None and len(df):
                for idx, r in df.iterrows():
                    history.append({
                        "period": str(idx)[:10],
                        "eps_actual": _f(r.get("epsActual")), "eps_estimate": _f(r.get("epsEstimate")),
                        "surprise_pct": _f(r.get("surprisePercent")),
                    })
        except Exception:
            pass
        estimates = []
        try:
            df = t.earnings_estimate
            if df is not None and len(df):
                for idx, r in df.iterrows():
                    estimates.append({
                        "period": str(idx),
                        "avg": _f(r.get("avg")), "low": _f(r.get("low")), "high": _f(r.get("high")),
                        "year_ago_eps": _f(r.get("yearAgoEps")), "num_analysts": _f(r.get("numberOfAnalysts")),
                        "growth": _f(r.get("growth")),
                    })
        except Exception:
            pass
        revisions = {}
        try:
            df = t.eps_revisions
            if df is not None and len(df):
                r0 = df.iloc[0]
                revisions = {"up_7d": _f(r0.get("upLast7days")), "up_30d": _f(r0.get("upLast30days")),
                             "down_7d": _f(r0.get("downLast7Days")), "down_30d": _f(r0.get("downLast30days"))}
        except Exception:
            pass
        return {"symbol": symbol, "history": history, "estimates": estimates,
                "revisions": revisions, "source": "yfinance"}

    return memory.cached(f"earnings:{symbol}", 3600, produce)
