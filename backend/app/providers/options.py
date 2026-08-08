"""Options chains (yfinance, delayed) with greeks computed locally via Black-Scholes.

Free options data is the weakest class — everything here is labeled ~15m DELAYED
and greeks are approximate (BS on the delayed mid, flat risk-free rate).
"""
from __future__ import annotations

import math
import datetime as dt

import yfinance as yf

from app.cache.store import memory
from app.config import get_settings

_S = get_settings()
_RISK_FREE = 0.043  # ~3M T-bill; refine from FRED DGS3MO when key present


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def _greeks(spot, strike, t, iv, is_call, r=_RISK_FREE) -> dict:
    """Black-Scholes greeks. t in years, iv as decimal."""
    if not all([spot, strike, iv]) or t <= 0 or iv <= 0:
        return {k: None for k in ("delta", "gamma", "theta", "vega", "rho")}
    d1 = (math.log(spot / strike) + (r + 0.5 * iv * iv) * t) / (iv * math.sqrt(t))
    d2 = d1 - iv * math.sqrt(t)
    pdf = _norm_pdf(d1)
    if is_call:
        delta = _norm_cdf(d1)
        theta = (-spot * pdf * iv / (2 * math.sqrt(t))
                 - r * strike * math.exp(-r * t) * _norm_cdf(d2)) / 365
        rho = strike * t * math.exp(-r * t) * _norm_cdf(d2) / 100
    else:
        delta = _norm_cdf(d1) - 1
        theta = (-spot * pdf * iv / (2 * math.sqrt(t))
                 + r * strike * math.exp(-r * t) * _norm_cdf(-d2)) / 365
        rho = -strike * t * math.exp(-r * t) * _norm_cdf(-d2) / 100
    gamma = pdf / (spot * iv * math.sqrt(t))
    vega = spot * pdf * math.sqrt(t) / 100
    return {"delta": round(delta, 4), "gamma": round(gamma, 5),
            "theta": round(theta, 4), "vega": round(vega, 4), "rho": round(rho, 4)}


def list_expirations(symbol: str) -> list[str]:
    symbol = symbol.upper()
    return memory.cached(f"opt:exp:{symbol}", 3600,
                         lambda: list(yf.Ticker(symbol).options or []))


def get_chain(symbol: str, expiration: str | None = None) -> dict:
    symbol = symbol.upper()
    key = f"opt:chain:{symbol}:{expiration or 'next'}"

    def produce() -> dict:
        t = yf.Ticker(symbol)
        exps = list(t.options or [])
        if not exps:
            return {"symbol": symbol, "expiration": None, "spot": None,
                    "calls": [], "puts": [], "freshness": "~15m DELAYED"}
        exp = expiration if expiration in exps else exps[0]
        spot = (getattr(t, "fast_info", {}) or {}).get("lastPrice")
        chain = t.option_chain(exp)
        days = max((dt.date.fromisoformat(exp) - dt.date.today()).days, 0)
        tyears = days / 365 or 1e-6

        def rows(df, is_call):
            out = []
            for _, o in df.iterrows():
                iv = float(o.get("impliedVolatility") or 0)
                strike = float(o["strike"])
                g = _greeks(spot, strike, tyears, iv, is_call)
                out.append({
                    "strike": strike,
                    "last": _f(o.get("lastPrice")), "bid": _f(o.get("bid")),
                    "ask": _f(o.get("ask")), "volume": _f(o.get("volume")),
                    "open_interest": _f(o.get("openInterest")),
                    "iv": round(iv * 100, 2) if iv else None, **g,
                    "itm": bool(o.get("inTheMoney")),
                })
            return out

        return {
            "symbol": symbol, "expiration": exp, "expirations": exps,
            "spot": spot, "days_to_exp": days,
            "calls": rows(chain.calls, True), "puts": rows(chain.puts, False),
            "source": "yfinance", "freshness": "~15m DELAYED",
        }

    return memory.cached(key, 120, produce)


def _f(v):
    try:
        f = float(v)
        return None if math.isnan(f) else f
    except (TypeError, ValueError):
        return None


def max_pain(symbol: str, expiration: str | None = None) -> dict:
    """Max-pain strike (where total option-holder value is minimized = most
    contracts expire worthless), plus OI-by-strike and put/call ratio."""
    symbol = symbol.upper()
    key = f"opt:maxpain:{symbol}:{expiration or 'next'}"

    def produce() -> dict:
        chain = get_chain(symbol, expiration)
        calls, puts = chain["calls"], chain["puts"]
        if not calls and not puts:
            return {"symbol": symbol, "expiration": chain.get("expiration"),
                    "max_pain": None, "by_strike": [], "freshness": "~15m DELAYED"}

        strikes = sorted({r["strike"] for r in calls} | {r["strike"] for r in puts})
        call_oi = {r["strike"]: (r["open_interest"] or 0) for r in calls}
        put_oi = {r["strike"]: (r["open_interest"] or 0) for r in puts}

        # cash value to option holders if price settles at each candidate strike
        pain = []
        for settle in strikes:
            call_pain = sum((settle - k) * call_oi.get(k, 0) for k in strikes if settle > k)
            put_pain = sum((k - settle) * put_oi.get(k, 0) for k in strikes if settle < k)
            pain.append((settle, call_pain + put_pain))
        mp = min(pain, key=lambda x: x[1])[0] if pain else None

        total_call_oi = sum(call_oi.values())
        total_put_oi = sum(put_oi.values())
        pcr = round(total_put_oi / total_call_oi, 2) if total_call_oi else None

        by_strike = [{"strike": k, "call_oi": call_oi.get(k, 0), "put_oi": put_oi.get(k, 0)}
                     for k in strikes]
        return {
            "symbol": symbol, "expiration": chain.get("expiration"),
            "expirations": chain.get("expirations", []),
            "spot": chain.get("spot"), "days_to_exp": chain.get("days_to_exp"),
            "max_pain": mp, "put_call_ratio": pcr,
            "total_call_oi": total_call_oi, "total_put_oi": total_put_oi,
            "by_strike": by_strike, "source": "yfinance", "freshness": "~15m DELAYED",
        }

    return memory.cached(key, 120, produce)
