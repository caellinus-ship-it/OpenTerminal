"""Volatility regime from the VIX term structure.

VIX is 30-day implied vol; VIX3M is 3-month. Their ratio is the cleanest free
read on market stress available:

  ratio < 1  (contango)        calm — near-term vol cheaper than longer-dated,
                               the normal state most of the time
  ratio > 1  (backwardation)   stress — the market is paying up for immediate
                               protection; historically clusters around
                               drawdowns and marks risk-off regimes

This is the missing explanation for the risk-managed book: portfolio_engine's
SPY-200dma trend overlay and vol targeting already de-risk automatically, but
the terminal never told you WHY. Backwardation is usually why.

Both symbols are free via yfinance, which the terminal already depends on.
"""
from __future__ import annotations

import yfinance as yf

from app.cache.store import memory

# ^VIX = 30-day, ^VIX3M = 93-day. ^GSPC for the drawdown overlay.
_SYMBOLS = ["^VIX", "^VIX3M", "^GSPC"]


def vol_regime(period: str = "2y") -> dict:
    """VIX/VIX3M ratio with history, current regime, and SPX drawdown overlay."""
    def produce() -> dict:
        raw = yf.download(_SYMBOLS, period=period, interval="1d",
                          auto_adjust=False, group_by="column",
                          progress=False, threads=True)
        close = raw["Close"].dropna(how="all")
        for s in ("^VIX", "^VIX3M"):
            if s not in close.columns:
                return {"error": f"{s} unavailable from yfinance"}

        cols = ["^VIX", "^VIX3M"] + (["^GSPC"] if "^GSPC" in close.columns else [])
        df = close[cols].dropna(subset=["^VIX", "^VIX3M"])
        if df.empty:
            return {"error": "no overlapping VIX / VIX3M history"}

        ratio = (df["^VIX"] / df["^VIX3M"]).astype(float)
        vix = df["^VIX"].astype(float)

        # SPX drawdown from running peak, for the overlay
        dd = None
        if "^GSPC" in df.columns:
            spx = df["^GSPC"].astype(float)
            dd = (spx / spx.cummax() - 1.0) * 100

        last_ratio = float(ratio.iloc[-1])
        inverted = last_ratio > 1.0

        # How unusual is today? Percentile of the ratio over the window.
        pctile = float((ratio <= last_ratio).mean() * 100)
        days_inverted_90 = (int((ratio.iloc[-90:] > 1.0).sum()) if len(ratio) >= 90
                            else int((ratio > 1.0).sum()))
        share_inverted = float((ratio > 1.0).mean() * 100)

        step = max(1, len(ratio) // 400)          # downsample for transport
        series = []
        for i in range(0, len(ratio), step):
            row = {"date": str(ratio.index[i].date()),
                   "ratio": round(float(ratio.iloc[i]), 4),
                   "vix": round(float(vix.iloc[i]), 2)}
            if dd is not None:
                row["spx_drawdown_pct"] = round(float(dd.iloc[i]), 2)
            series.append(row)

        # yfinance's ^VIX3M feed is sparse and frequently lags ^VIX by weeks.
        # The dropna above silently truncates the whole series to VIX3M's last
        # date, which would present stale data as the CURRENT regime — the exact
        # failure this panel must not have. Measure the gap and surface it.
        ratio_date = ratio.index[-1]
        vix_date = close["^VIX"].dropna().index[-1]
        stale_days = int((vix_date - ratio_date).days)

        return {
            "as_of": str(ratio_date.date()),
            "vix_as_of": str(vix_date.date()),
            "stale_days": stale_days,
            # A term-structure read more than a few sessions old is context, not
            # a current regime — the UI must say so rather than imply freshness.
            "is_stale": stale_days > 3,
            "vix": round(float(vix.iloc[-1]), 2),
            "vix3m": round(float(df["^VIX3M"].iloc[-1]), 2),
            "ratio": round(last_ratio, 4),
            "regime": "backwardation" if inverted else "contango",
            "stressed": inverted,
            "ratio_percentile": round(pctile, 1),
            "days_inverted_last_90": days_inverted_90,
            "pct_of_window_inverted": round(share_inverted, 1),
            "window": period,
            "series": series,
            "source": "yfinance ^VIX / ^VIX3M / ^GSPC",
            "freshness": "EOD",
            "disclaimer": (
                "Term-structure inversion is a well-known risk-off marker, not a "
                "timing signal — it can persist for weeks, and it inverts on "
                "shocks that resolve immediately. Read it as context for why the "
                "risk-managed book is de-risking, not as an entry or exit "
                "trigger. VIX levels are end-of-day, and yfinance's ^VIX3M feed "
                "is sparse — when `is_stale` is set, the ratio is as of an older "
                "session than spot VIX and describes that day, not today."
            ),
        }

    return memory.cached(f"volregime:{period}", 900, produce)
