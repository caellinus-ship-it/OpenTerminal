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
    """P/L per share at expiration for one leg, scaled by the leg's qty."""
    k, prem = leg["strike"], leg["price"] or 0
    sign = 1 if leg["side"] == "long" else -1
    qty = leg.get("qty") or 1
    if leg["type"] == "call":
        intrinsic = max(spot - k, 0)
    elif leg["type"] == "put":
        intrinsic = max(k - spot, 0)
    else:  # underlying stock leg
        return sign * (spot - k) * qty
    return sign * (intrinsic - prem) * qty


def _analyze(legs: list[dict], spot: float) -> dict:
    """Net premium, expiration payoff curve, breakevens, and max P/L.

    Max profit/loss are read off a sampled price window, so a strategy that is
    unbounded (naked long call, short put...) would otherwise report whatever
    number happened to fall at the edge of the window — an artifact of the
    sampling range, not a real bound. Detect that and say so instead.
    """
    net_premium = 0.0
    for leg in legs:
        if leg["type"] == "stock":
            continue
        net_premium += (leg["price"] or 0) * (leg.get("qty") or 1) * \
                       (1 if leg["side"] == "long" else -1)

    lo_px, hi_px = spot * 0.5, spot * 1.5
    n = 120
    curve = []
    for i in range(n + 1):
        px = lo_px + (hi_px - lo_px) * i / n
        curve.append({"price": round(px, 2),
                      "pl": round(sum(_leg_payoff(l, px) for l in legs), 2)})

    pls = [c["pl"] for c in curve]
    mx, mn = max(pls), min(pls)
    # unbounded if the extreme sits at a boundary AND is still moving there
    up_unbounded = pls[-1] >= mx - 1e-9 and pls[-1] > pls[-2]
    down_unbounded = pls[0] >= mx - 1e-9 and pls[0] > pls[1]
    maxloss_up = pls[-1] <= mn + 1e-9 and pls[-1] < pls[-2]
    maxloss_down = pls[0] <= mn + 1e-9 and pls[0] < pls[1]

    breakevens = []
    for i in range(1, len(curve)):
        a, b = curve[i - 1]["pl"], curve[i]["pl"]
        if (a < 0 <= b) or (a > 0 >= b):
            x0, x1 = curve[i - 1]["price"], curve[i]["price"]
            t = abs(a) / (abs(a) + abs(b)) if (a != b) else 0
            breakevens.append(round(x0 + (x1 - x0) * t, 2))

    return {
        "net_premium": round(net_premium, 2),
        "max_profit": round(mx, 2),
        "max_loss": round(mn, 2),
        "max_profit_unbounded": bool(up_unbounded or down_unbounded),
        "max_loss_unbounded": bool(maxloss_up or maxloss_down),
        "breakevens": breakevens,
        "curve": curve,
        "price_range": [round(lo_px, 2), round(hi_px, 2)],
    }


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

    return {
        "symbol": symbol, "preset": preset, "name": PRESETS.get(preset, preset),
        "expiration": chain.get("expiration"), "expirations": chain.get("expirations", []),
        "spot": spot, "legs": legs,
        **_analyze(legs, spot),
        "freshness": "~15m DELAYED", "source": "yfinance chain (mid)",
    }


def strikes(symbol: str, expiration: str | None = None) -> dict:
    """Available strikes per side, for the custom-leg builder's pickers."""
    chain = options.get_chain(symbol.upper(), expiration)
    def _rows(rows):
        return [{"strike": r["strike"], "mid": _mid(r), "iv": r.get("iv"),
                 "open_interest": r.get("open_interest"), "itm": r.get("itm")}
                for r in rows if _mid(r) is not None]
    return {
        "symbol": symbol.upper(), "spot": chain.get("spot"),
        "expiration": chain.get("expiration"),
        "expirations": chain.get("expirations", []),
        "calls": _rows(chain.get("calls", [])),
        "puts": _rows(chain.get("puts", [])),
        "freshness": "~15m DELAYED",
    }


def build_custom(symbol: str, legs_in: list[dict], expiration: str | None = None) -> dict:
    """Payoff for an arbitrary user-defined leg set.

    Each leg: {type: call|put|stock, side: long|short, strike: float, qty: int}.
    Option legs are re-priced from the live chain at the mid so the payoff
    reflects current quotes rather than whatever the client last saw.
    """
    symbol = symbol.upper()
    chain = options.get_chain(symbol, expiration)
    spot = chain.get("spot")
    if not spot:
        return {"symbol": symbol, "error": "no chain data"}
    by_strike = {
        "call": {r["strike"]: r for r in chain.get("calls", [])},
        "put": {r["strike"]: r for r in chain.get("puts", [])},
    }

    legs: list[dict] = []
    for raw in legs_in:
        kind = str(raw.get("type", "")).lower()
        side = "short" if str(raw.get("side", "long")).lower() == "short" else "long"
        qty = max(1, int(raw.get("qty") or 1))
        if kind == "stock":
            legs.append({"type": "stock", "side": side, "strike": round(spot, 2),
                         "price": round(spot, 2), "qty": qty})
            continue
        if kind not in ("call", "put"):
            return {"symbol": symbol, "error": f"unknown leg type {kind!r}"}
        try:
            k = float(raw.get("strike"))
        except (TypeError, ValueError):
            return {"symbol": symbol, "error": "leg is missing a numeric strike"}
        row = by_strike[kind].get(k) or _nearest(list(by_strike[kind].values()), k)
        if row is None:
            return {"symbol": symbol, "error": f"no {kind} strikes available"}
        legs.append({"type": kind, "side": side, "strike": row["strike"],
                     "price": _mid(row), "qty": qty})

    if not legs:
        return {"symbol": symbol, "error": "add at least one leg"}
    if len(legs) > 8:
        return {"symbol": symbol, "error": "max 8 legs"}

    return {
        "symbol": symbol, "preset": "custom", "name": "Custom",
        "expiration": chain.get("expiration"), "expirations": chain.get("expirations", []),
        "spot": spot, "legs": legs,
        **_analyze(legs, spot),
        "freshness": "~15m DELAYED", "source": "yfinance chain (mid)",
    }
