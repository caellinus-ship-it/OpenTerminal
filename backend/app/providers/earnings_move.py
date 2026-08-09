"""Options-implied earnings move vs. what the stock actually did.

The gap between the move options price in ahead of earnings and the move the
stock delivers is one of the better-documented edges available on free data:
if implied consistently overshoots realised, the premium is rich; if it
undershoots, it's cheap.

Two halves, both from data the terminal already pulls:

  implied  ATM straddle (call mid + put mid at the strike nearest spot) on the
           first expiry AFTER the next earnings date, as a % of spot
  actual   for each past earnings date, the return of the ONE session that
           actually absorbed the announcement

That second part is where these panels usually go wrong. Earnings land either
before the open or after the close, and the two imply different sessions:

  after close  (hour >= 16 ET)  ->  the NEXT session moves
  before open  (hour < 12 ET)   ->  THAT session moves

yfinance's `earnings_dates` index is timezone-aware and carries the hour, so
the timing is read rather than assumed. Where the hour is ambiguous (midday or
missing) the row is marked `timing: "unknown"` and the larger of the two
adjacent sessions is used — flagged in the payload, not silently folded in.

Requires lxml (yfinance parses the earnings table with it).
"""
from __future__ import annotations

import datetime as dt
import statistics

import yfinance as yf

from app.cache.store import memory
from app.providers import options

_AMC_HOUR = 16          # 16:00 ET and later = after the close
_BMO_HOUR = 12          # before noon ET = before the open
# Beyond this many days between earnings and the expiry, the straddle is mostly
# ordinary time value rather than the event, and the implied-vs-realised
# comparison stops meaning anything.
_MAX_GAP_DAYS = 10


def _mid(row: dict) -> float | None:
    b, a = row.get("bid"), row.get("ask")
    if b and a:
        return (b + a) / 2
    return row.get("last") or None


def _implied_move(symbol: str, after_date) -> dict:
    """ATM straddle on the first expiry at/after `after_date`, as % of spot."""
    exps = options.list_expirations(symbol)
    if not exps:
        return {"error": "no option expirations"}
    target = None
    if after_date is not None:
        iso = after_date.strftime("%Y-%m-%d")
        target = next((e for e in exps if e >= iso), None)
    exp = target or exps[0]

    chain = options.get_chain(symbol, exp)
    spot = chain.get("spot")
    calls, puts = chain.get("calls", []), chain.get("puts", [])
    if not spot or not calls or not puts:
        return {"error": "no chain data"}

    def nearest(rows):
        priced = [r for r in rows if _mid(r) is not None]
        return min(priced, key=lambda r: abs(r["strike"] - spot)) if priced else None

    c, p = nearest(calls), nearest(puts)
    if not c or not p:
        return {"error": "no priced ATM options"}

    straddle = (_mid(c) or 0) + (_mid(p) or 0)

    # How much dead time the straddle carries BEYOND the announcement. A
    # straddle expiring two days after earnings is mostly the event; one
    # expiring three months after is mostly ordinary time value, and comparing
    # it to a one-day realised move is comparing different quantities. Measure
    # the gap so the caller can refuse the comparison instead of dressing it up.
    gap = None
    if after_date is not None:
        gap = (dt.date.fromisoformat(exp) - after_date.date()).days

    return {
        "expiration": exp,
        "days_to_exp": chain.get("days_to_exp"),
        "strike": c["strike"],
        "straddle": round(straddle, 2),
        "implied_move_pct": round(straddle / spot * 100, 2),
        "spot": spot,
        "covers_earnings": bool(after_date is not None and target is not None),
        "days_expiry_after_earnings": gap,
        "reliable": gap is not None and gap <= _MAX_GAP_DAYS,
    }


def earnings_move(symbol: str, lookback: int = 12) -> dict:
    """Implied move for the next earnings vs the distribution of past moves."""
    symbol = symbol.upper()

    def produce() -> dict:
        tk = yf.Ticker(symbol)
        try:
            ed = tk.earnings_dates
        except Exception as e:
            return {"symbol": symbol, "error": f"earnings dates unavailable: {e}"}
        if ed is None or len(ed) == 0:
            return {"symbol": symbol, "error": "no earnings dates for this symbol"}

        hist = tk.history(period="5y", interval="1d", auto_adjust=False)
        if hist is None or hist.empty:
            return {"symbol": symbol, "error": "no price history"}
        closes = hist["Close"].dropna()
        # Compare on plain dates in the price index's own timezone, so the
        # announcement never lands a day off at the tz boundary.
        cal = [d.date() for d in closes.index]

        today = dt.date.today()
        past = sorted([t for t in ed.index if t.date() < today], reverse=True)
        upcoming = sorted([t for t in ed.index if t.date() >= today])
        next_earnings = upcoming[0] if upcoming else None

        def ret(j: int) -> float | None:
            if j <= 0 or j >= len(closes):
                return None
            prev, cur = float(closes.iloc[j - 1]), float(closes.iloc[j])
            return (cur / prev - 1) * 100 if prev else None

        rows = []
        for ts in past[:lookback]:
            d = ts.date()
            timing = ("after close" if ts.hour >= _AMC_HOUR
                      else "before open" if ts.hour < _BMO_HOUR else "unknown")
            # first session on/after the announcement date
            i = next((k for k, cd in enumerate(cal) if cd >= d), None)
            if i is None or i == 0:
                continue

            same, nxt = ret(i), ret(i + 1)
            if timing == "after close":
                move, used = nxt, "next session"
            elif timing == "before open":
                move, used = same, "same session"
            else:
                cands = [x for x in (same, nxt) if x is not None]
                if not cands:
                    continue
                move = max(cands, key=abs)
                used = "larger adjacent (timing unknown)"
            if move is None:
                continue
            rows.append({
                "date": d.isoformat(), "timing": timing, "session_used": used,
                "move_pct": round(move, 2), "abs_move_pct": round(abs(move), 2),
            })

        if not rows:
            return {"symbol": symbol, "error": "no usable past earnings moves"}

        abs_moves = [r["abs_move_pct"] for r in rows]
        implied = _implied_move(symbol, next_earnings)
        median_abs = round(statistics.median(abs_moves), 2)

        out = {
            "symbol": symbol,
            "next_earnings": next_earnings.date().isoformat() if next_earnings is not None else None,
            "next_earnings_timing": (
                ("after close" if next_earnings.hour >= _AMC_HOUR
                 else "before open" if next_earnings.hour < _BMO_HOUR else "unknown")
                if next_earnings is not None else None),
            "implied": implied,
            "history": rows,
            "n_quarters": len(rows),
            "median_abs_move_pct": median_abs,
            "mean_abs_move_pct": round(statistics.mean(abs_moves), 2),
            "max_abs_move_pct": round(max(abs_moves), 2),
            "min_abs_move_pct": round(min(abs_moves), 2),
            "up_quarters": sum(1 for r in rows if r["move_pct"] > 0),
            "down_quarters": sum(1 for r in rows if r["move_pct"] < 0),
            "source": "yfinance earnings dates + daily closes; ATM straddle from chain",
            "freshness": "~15m DELAYED",
        }

        imp = implied.get("implied_move_pct")
        gap = implied.get("days_expiry_after_earnings")
        if imp is not None and implied.get("reliable"):
            beat = sum(1 for m in abs_moves if m > imp)
            out["exceeded_implied_count"] = beat
            out["exceeded_implied_pct"] = round(beat / len(abs_moves) * 100, 1)
            out["implied_vs_median_pts"] = round(imp - median_abs, 2)
            out["premium_verdict"] = (
                "implied above the historical median — options are pricing a "
                "bigger move than this name usually delivers"
                if imp > median_abs else
                "implied below the historical median — options are pricing a "
                "smaller move than this name usually delivers")
        elif imp is not None:
            # Refuse the comparison rather than publish a number that looks like
            # a signal and isn't. The straddle is still shown, labelled for what
            # it actually is.
            out["implied_warning"] = (
                f"The nearest expiry after earnings ({implied.get('expiration')}) "
                f"lands {gap} days later and is {implied.get('days_to_exp')} days out, "
                "so this straddle prices months of ordinary vol, not the "
                "announcement. Comparing it to a one-session realised move would "
                "be misleading, so the implied-vs-realised verdict is withheld "
                "until an expiry near the event lists.")

        unknown = sum(1 for r in rows if r["timing"] == "unknown")
        out["unknown_timing_count"] = unknown
        out["disclaimer"] = (
            "The straddle spans the whole expiry, not just the announcement, so "
            "the implied move is an UPPER bound on the pure earnings component — "
            "expect it above realised even when premium is fairly priced. Only "
            f"{len(rows)} quarters here, a small sample for a distribution. "
            "Past-move timing is inferred from the reported hour (after-close vs "
            "before-open)"
            + (f"; {unknown} row(s) had an ambiguous hour and use the larger "
               "adjacent session, which overstates them" if unknown else "")
            + ". Delayed chain data. Not a recommendation to buy or sell premium."
        )
        return out

    return memory.cached(f"earnmove:{symbol}:{lookback}", 900, produce)
