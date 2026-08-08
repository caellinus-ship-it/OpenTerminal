"""Options strategy builder + expiration payoff.

Given a symbol, expiration and a preset strategy, picks appropriate strikes from
the live (delayed) chain, prices the legs at the mid, and returns the per-leg
definition plus the expiration payoff curve, breakeven(s), and max profit/loss.

Educational — uses delayed quotes; not a recommendation.
"""
from __future__ import annotations

from app.providers import options

PRESETS = {
    "long_call": "Long Call",
    "long_put": "Long Put",
    "covered_call": "Covered Call",
    "bull_call_spread": "Bull Call Spread",
    "bear_put_spread": "Bear Put Spread",
    "long_straddle": "Long Straddle",
    "long_strangle": "Long Strangle",
    "iron_condor": "Iron Condor",
}


def _mid(row: dict) -> float | None:
    b, a = row.get("bid"), row.get("ask")
    if b and a:
        return round((b + a) / 2, 2)
    return row.get("last")


def _nearest(rows: list[dict], target: float) -> dict | None:
    rows = [r for r in rows if _mid(r) is not None]
    if not rows:
        return None
    return min(rows, key=lambda r: abs(r["strike"] - target))


def _leg(kind: str, side: str, row: dict) -> dict:
    return {"type": kind, "side": side, "strike": row["strike"],
            "price": _mid(row), "qty": 1}


def _leg_payoff(leg: dict, spot: float) -> float:
    """P/L per share at expiration for one leg (1 contract = 1x here)."""
    k, prem = leg["strike"], leg["price"] or 0
    sign = 1 if leg["side"] == "long" else -1
    if leg["type"] == "call":
        intrinsic = max(spot - k, 0)
    elif leg["type"] == "put":
        intrinsic = max(k - spot, 0)
    else:  # underlying stock leg
        intrinsic = spot - k
        return sign * intrinsic
    return sign * (intrinsic - prem)


def build(symbol: str, preset: str, expiration: str | None = None) -> dict:
    symbol = symbol.upper()
    chain = options.get_chain(symbol, expiration)
    spot = chain.get("spot")
    calls, puts = chain.get("calls", []), chain.get("puts", [])
    if not spot or (not calls and not puts):
        return {"symbol": symbol, "error": "no chain data"}

    step = max(round(spot * 0.05), 1)
    legs: list[dict] = []

    if preset == "long_call":
        r = _nearest(calls, spot)
        if r: legs = [_leg("call", "long", r)]
    elif preset == "long_put":
        r = _nearest(puts, spot)
        if r: legs = [_leg("put", "long", r)]
    elif preset == "covered_call":
        r = _nearest(calls, spot + step)
        if r:
            legs = [{"type": "stock", "side": "long", "strike": spot, "price": spot, "qty": 1},
                    _leg("call", "short", r)]
    elif preset == "bull_call_spread":
        lo, hi = _nearest(calls, spot), _nearest(calls, spot + step * 2)
        if lo and hi and lo["strike"] != hi["strike"]:
            legs = [_leg("call", "long", lo), _leg("call", "short", hi)]
    elif preset == "bear_put_spread":
        hi, lo = _nearest(puts, spot), _nearest(puts, spot - step * 2)
        if lo and hi and lo["strike"] != hi["strike"]:
            legs = [_leg("put", "long", hi), _leg("put", "short", lo)]
    elif preset == "long_straddle":
        c, p = _nearest(calls, spot), _nearest(puts, spot)
        if c and p: legs = [_leg("call", "long", c), _leg("put", "long", p)]
    elif preset == "long_strangle":
        c, p = _nearest(calls, spot + step), _nearest(puts, spot - step)
        if c and p: legs = [_leg("call", "long", c), _leg("put", "long", p)]
    elif preset == "iron_condor":
        pl, ps = _nearest(puts, spot - step * 3), _nearest(puts, spot - step)
        cs, cl = _nearest(calls, spot + step), _nearest(calls, spot + step * 3)
        if all([pl, ps, cs, cl]):
            legs = [_leg("put", "long", pl), _leg("put", "short", ps),
                    _leg("call", "short", cs), _leg("call", "long", cl)]

    if not legs:
        return {"symbol": symbol, "error": "could not build strategy from chain"}

    # net debit (>0 = you pay) / credit (<0 = you receive), excluding stock leg cost
    net_premium = 0.0
    for leg in legs:
        if leg["type"] == "stock":
            continue
        net_premium += (leg["price"] or 0) * (1 if leg["side"] == "long" else -1)

    # payoff curve across a spot range
    lo_px, hi_px = spot * 0.7, spot * 1.3
    n = 80
    curve = []
    for i in range(n + 1):
        px = lo_px + (hi_px - lo_px) * i / n
        pl = sum(_leg_payoff(leg, px) for leg in legs)
        # subtract stock leg basis already handled in _leg_payoff via strike=spot
        curve.append({"price": round(px, 2), "pl": round(pl, 2)})

    pls = [c["pl"] for c in curve]
    # breakevens = sign changes in P/L curve
    breakevens = []
    for i in range(1, len(curve)):
        a, b = curve[i - 1]["pl"], curve[i]["pl"]
        if (a < 0 <= b) or (a > 0 >= b):
            # linear interp
            x0, x1 = curve[i - 1]["price"], curve[i]["price"]
            t = abs(a) / (abs(a) + abs(b)) if (a != b) else 0
            breakevens.append(round(x0 + (x1 - x0) * t, 2))

    return {
        "symbol": symbol, "preset": preset, "name": PRESETS.get(preset, preset),
        "expiration": chain.get("expiration"), "expirations": chain.get("expirations", []),
        "spot": spot, "legs": legs,
        "net_premium": round(net_premium, 2),
        "max_profit": round(max(pls), 2), "max_loss": round(min(pls), 2),
        "breakevens": breakevens, "curve": curve,
        "freshness": "~15m DELAYED", "source": "yfinance chain (mid)",
    }
