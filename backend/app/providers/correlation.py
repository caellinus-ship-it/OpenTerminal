"""Return-correlation matrix across a set of tickers.

Pearson correlation of daily returns over a lookback window. Uses cached daily
bars so it's cheap to recompute. Powers a diversification heatmap in the UI.
"""
from __future__ import annotations

import math

from app.cache.store import memory
from app.providers import equities


def _returns(symbol: str, lookback: int) -> list[float]:
    closes = [b.close for b in equities.get_bars(symbol, "1d").bars][-(lookback + 1):]
    return [closes[i] / closes[i - 1] - 1 for i in range(1, len(closes))]


def _pearson(a: list[float], b: list[float]) -> float | None:
    n = min(len(a), len(b))
    if n < 20:
        return None
    a, b = a[-n:], b[-n:]
    ma, mb = sum(a) / n, sum(b) / n
    cov = sum((a[i] - ma) * (b[i] - mb) for i in range(n))
    va = math.sqrt(sum((x - ma) ** 2 for x in a))
    vb = math.sqrt(sum((x - mb) ** 2 for x in b))
    if va == 0 or vb == 0:
        return None
    return cov / (va * vb)


def matrix(symbols: list[str], lookback: int = 90) -> dict:
    symbols = [s.upper() for s in symbols][:15]  # cap for performance
    key = f"corr:{','.join(sorted(symbols))}:{lookback}"

    def produce() -> dict:
        rets: dict[str, list[float]] = {}
        for s in symbols:
            try:
                r = _returns(s, lookback)
                if r:
                    rets[s] = r
            except Exception:
                continue
        valid = list(rets.keys())
        grid: list[list[float | None]] = []
        for a in valid:
            row: list[float | None] = []
            for b in valid:
                if a == b:
                    row.append(1.0)
                else:
                    c = _pearson(rets[a], rets[b])
                    row.append(round(c, 2) if c is not None else None)
            grid.append(row)

        # average pairwise correlation = crude diversification read
        offdiag = [grid[i][j] for i in range(len(valid)) for j in range(len(valid))
                   if i != j and grid[i][j] is not None]
        avg = round(sum(offdiag) / len(offdiag), 2) if offdiag else None
        return {"symbols": valid, "matrix": grid, "lookback": lookback,
                "avg_correlation": avg, "source": "daily returns (Pearson)"}

    return memory.cached(key, 600, produce)
