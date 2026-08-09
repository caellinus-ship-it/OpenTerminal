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


def _bs_gamma(spot: float, strike: float, t: float, iv: float,
              r: float = _RISK_FREE) -> float:
    """Black-Scholes gamma, unrounded. Same formula as _greeks but callable at an
    arbitrary spot so the zero-gamma level can be solved for numerically."""
    if not (spot and strike and iv) or t <= 0 or iv <= 0:
        return 0.0
    d1 = (math.log(spot / strike) + (r + 0.5 * iv * iv) * t) / (iv * math.sqrt(t))
    return _norm_pdf(d1) / (spot * iv * math.sqrt(t))


def _net_gex_at(rows: list[dict], spot: float) -> float:
    """Net dealer gamma exposure ($ per 1% move) if spot were `spot`."""
    total = 0.0
    for r in rows:
        g = _bs_gamma(spot, r["strike"], r["t"], r["iv"])
        total += r["sign"] * g * r["oi"] * 100 * spot * spot * 0.01
    return total


def gamma_exposure(symbol: str, expiration: str | None = None,
                   min_oi: int = 1) -> dict:
    """Dealer gamma exposure by strike, plus the zero-gamma flip level.

    Sign convention (the standard retail one, and an ASSUMPTION — surfaced in
    the UI): dealers are assumed long call gamma and short put gamma. Nobody
    outside the dealers knows the true book, so this models positioning rather
    than observing it.

    Units: $ of dealer gamma per 1% move in the underlying
    (gamma x OI x 100 x spot^2 x 0.01).
    """
    symbol = symbol.upper()
    key = f"opt:gex:{symbol}:{expiration or 'next'}:{min_oi}"

    def produce() -> dict:
        chain = get_chain(symbol, expiration)
        spot = chain.get("spot")
        if not spot:
            return {"symbol": symbol, "error": "no chain data"}
        days = chain.get("days_to_exp") or 0
        t = max(days, 1) / 365.0        # floor at a day; 0-DTE gamma explodes

        rows, by_strike = [], {}
        for side, sign, chain_rows in (("call", 1, chain.get("calls", [])),
                                       ("put", -1, chain.get("puts", []))):
            for o in chain_rows:
                oi, iv, k = o.get("open_interest"), o.get("iv"), o.get("strike")
                if not k or not oi or oi < min_oi or not iv:
                    continue
                iv_dec = iv / 100.0
                if not (0.02 <= iv_dec <= 3.0):
                    continue          # same junk filter the IV surface uses
                rows.append({"strike": k, "oi": oi, "iv": iv_dec,
                             "t": t, "sign": sign})
                g = _bs_gamma(spot, k, t, iv_dec)
                gex = sign * g * oi * 100 * spot * spot * 0.01
                b = by_strike.setdefault(k, {"strike": k, "call_gex": 0.0,
                                             "put_gex": 0.0, "call_oi": 0,
                                             "put_oi": 0})
                b[f"{side}_gex"] += gex
                b[f"{side}_oi"] += oi

        if not rows:
            return {"symbol": symbol, "error": "no strikes with open interest"}

        strikes = sorted(by_strike.values(), key=lambda x: x["strike"])
        for b in strikes:
            b["net_gex"] = round(b["call_gex"] + b["put_gex"], 2)
            b["call_gex"] = round(b["call_gex"], 2)
            b["put_gex"] = round(b["put_gex"], 2)

        total = _net_gex_at(rows, spot)

        # Zero-gamma level: scan a grid +/-25% around spot and bisect the first
        # sign change, RECOMPUTING gamma at each candidate spot. Reading the
        # crossover off a cumulative-sum-at-current-spot curve is a different
        # quantity and a common way these panels get it wrong.
        flip = None
        lo, hi = spot * 0.75, spot * 1.25
        n = 60
        prev_s = lo
        prev_v = _net_gex_at(rows, lo)
        for i in range(1, n + 1):
            s = lo + (hi - lo) * i / n
            v = _net_gex_at(rows, s)
            if prev_v == 0:
                flip = round(prev_s, 2)
                break
            if (prev_v < 0) != (v < 0):
                for _ in range(40):                      # bisect to convergence
                    mid = (prev_s + s) / 2
                    mv = _net_gex_at(rows, mid)
                    if (prev_v < 0) != (mv < 0):
                        s, v = mid, mv
                    else:
                        prev_s, prev_v = mid, mv
                flip = round((prev_s + s) / 2, 2)
                break
            prev_s, prev_v = s, v

        top = sorted(strikes, key=lambda b: -abs(b["net_gex"]))[:8]
        return {
            "symbol": symbol, "spot": spot,
            "expiration": chain.get("expiration"),
            "expirations": chain.get("expirations", []),
            "days_to_exp": days,
            "total_gex": round(total, 2),
            "regime": "positive" if total > 0 else "negative",
            "flip_point": flip,
            "strikes": strikes,
            "top_strikes": top,
            "source": "yfinance chain OI + local BS gamma",
            "freshness": "~15m DELAYED",
            "disclaimer": (
                "Dealer positioning MODEL, not an observation — it assumes "
                "dealers are long call gamma and short put gamma, which nobody "
                "outside the dealers can verify. Positive total = dealers hedge "
                "against moves (vol suppressed, mean-reverting); negative = they "
                "hedge with moves (vol amplified). Read it as a volatility-regime "
                "gauge, NOT a directional signal. Delayed chain data; gamma "
                "computed locally at a flat 4.3% risk-free rate."
            ),
        }

    return memory.cached(key, 300, produce)


def _surface_points(chain: dict, min_oi: int, min_iv: float, max_iv: float
                    ) -> tuple[list[dict], int]:
    """OTM-side IV points for one expiration, with the junk filtered out.

    Free chains are full of deep-OTM strikes quoted 0.00 bid / 0.01 ask. At a
    penny the minimum tick dominates the price, so the implied vol backed out
    of it explodes — TSLA 2-DTE puts were showing 200-238% IV on a zero-bid
    market. Those are artifacts, not vol, and they'd dominate a surface plot.
    Keep only strikes with a real two-sided market and some open interest, and
    read IV off the OTM side (the liquid one) of each strike.
    """
    spot = chain.get("spot")
    if not spot:
        return [], 0
    pts, dropped = [], 0
    for side, rows in (("put", chain.get("puts", [])), ("call", chain.get("calls", []))):
        for r in rows:
            k, iv = r.get("strike"), r.get("iv")
            # OTM side only: puts below spot, calls above
            if side == "put" and k > spot:
                continue
            if side == "call" and k < spot:
                continue
            if not iv or not k:
                continue
            iv_dec = iv / 100.0
            if (not r.get("bid")) or (r.get("open_interest") or 0) < min_oi \
                    or not (min_iv <= iv_dec <= max_iv):
                dropped += 1
                continue
            pts.append({"strike": k, "moneyness": round(k / spot, 4),
                        "iv": round(iv, 2), "side": side,
                        "open_interest": r.get("open_interest"),
                        "volume": r.get("volume")})
    pts.sort(key=lambda p: p["strike"])
    return pts, dropped


def iv_surface(symbol: str, max_expirations: int = 8, min_oi: int = 10,
               min_iv: float = 0.02, max_iv: float = 3.0) -> dict:
    """Implied-vol surface: IV across strikes x expirations, plus the ATM term
    structure and put/call skew. Liquidity-filtered (see _surface_points)."""
    symbol = symbol.upper()
    key = f"opt:surface:{symbol}:{max_expirations}:{min_oi}"

    def produce() -> dict:
        from concurrent.futures import ThreadPoolExecutor
        exps = list_expirations(symbol)
        if not exps:
            return {"symbol": symbol, "error": "no options for this symbol"}
        # sample evenly across the term so the surface spans near -> far dated
        # rather than showing eight near-dated weeklies
        if len(exps) > max_expirations:
            step = (len(exps) - 1) / (max_expirations - 1)
            idx = sorted({int(round(i * step)) for i in range(max_expirations)})
            exps = [exps[i] for i in idx]

        with ThreadPoolExecutor(max_workers=6) as ex:
            chains = list(ex.map(lambda e: get_chain(symbol, e), exps))

        spot = next((c.get("spot") for c in chains if c.get("spot")), None)
        slices, total_dropped = [], 0
        for exp, ch in zip(exps, chains):
            pts, dropped = _surface_points(ch, min_oi, min_iv, max_iv)
            total_dropped += dropped
            if not pts:
                continue
            # ATM = valid point whose moneyness is closest to 1
            atm = min(pts, key=lambda p: abs(p["moneyness"] - 1.0))
            skew = _skew(pts)
            slices.append({
                "expiration": exp, "days_to_exp": ch.get("days_to_exp"),
                "atm_iv": atm["iv"], "skew_pts": skew,
                "n_points": len(pts), "points": pts,
            })

        grid = _grid(slices)
        # raw points stay server-side: the grid is what the panel renders, and
        # shipping ~1k point objects per request just to re-bucket them client
        # side would bloat the payload for no gain.
        for s in slices:
            s.pop("points", None)

        return {
            "symbol": symbol, "spot": spot, "slices": slices, "grid": grid,
            "term_structure": [
                {"expiration": s["expiration"], "days_to_exp": s["days_to_exp"],
                 "atm_iv": s["atm_iv"], "skew_pts": s["skew_pts"]}
                for s in slices
            ],
            "filtered_out": total_dropped,
            "filters": {"min_open_interest": min_oi, "requires_nonzero_bid": True,
                        "iv_band_pct": [min_iv * 100, max_iv * 100]},
            "source": "yfinance chain (OTM side) + local BS",
            "freshness": "~15m DELAYED",
            "disclaimer": (
                "Free option chains quote deep-OTM strikes at 0.00x0.01, where "
                "the minimum tick implies absurd vol (200%+ observed). Points "
                f"without a live bid or with <{min_oi} open interest are dropped "
                f"({total_dropped} removed here) — the surface shows only strikes "
                "with a real two-sided market. Delayed data; greeks/IV approximate."
            ),
        }

    return memory.cached(key, 300, produce)


# Fixed moneyness columns (strike / spot) so every expiration row lines up.
_BUCKETS = [0.80, 0.85, 0.90, 0.95, 1.00, 1.05, 1.10, 1.15, 1.20]
_BUCKET_HALF = 0.025


def _grid(slices: list[dict]) -> dict:
    """Bucket the per-expiration points onto a shared moneyness axis so the
    panel can render a rectangular heatmap. Cells with no liquid strike in
    range stay null rather than being interpolated into existence."""
    rows = []
    lo = hi = None
    for s in slices:
        ivs: list[float | None] = []
        for b in _BUCKETS:
            near = [p["iv"] for p in s.get("points", [])
                    if abs(p["moneyness"] - b) <= _BUCKET_HALF]
            v = round(sum(near) / len(near), 2) if near else None
            ivs.append(v)
            if v is not None:
                lo = v if lo is None else min(lo, v)
                hi = v if hi is None else max(hi, v)
        rows.append({"expiration": s["expiration"], "days_to_exp": s["days_to_exp"],
                     "atm_iv": s["atm_iv"], "skew_pts": s["skew_pts"], "ivs": ivs})
    return {"moneyness": _BUCKETS, "rows": rows,
            "iv_min": lo, "iv_max": hi}


def _skew(points: list[dict]) -> float | None:
    """Put skew: IV at ~0.9 moneyness minus IV at ~1.1, in vol points. Positive
    = downside puts richer than upside calls (the usual equity shape)."""
    def _at(target: float) -> float | None:
        near = [p for p in points if abs(p["moneyness"] - target) <= 0.06]
        return (sum(p["iv"] for p in near) / len(near)) if near else None
    lo, hi = _at(0.90), _at(1.10)
    return round(lo - hi, 2) if (lo is not None and hi is not None) else None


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
