"""Simple SMA-crossover backtester on cached daily bars.

Long when fast SMA > slow SMA, flat otherwise (no shorting, no leverage).
Returns the equity curve plus standard stats. Educational — not investment advice.
"""
from __future__ import annotations

import math

from app.providers import equities


def _sma(vals: list[float], n: int) -> list[float | None]:
    out: list[float | None] = [None] * len(vals)
    s = 0.0
    for i, v in enumerate(vals):
        s += v
        if i >= n:
            s -= vals[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def run_sma_crossover(symbol: str, fast: int = 20, slow: int = 50,
                      capital: float = 10000.0) -> dict:
    bs = equities.get_bars(symbol, "1d")
    bars = bs.bars
    if len(bars) < slow + 5:
        return {"symbol": symbol, "error": "not enough history"}

    closes = [b.close for b in bars]
    times = [b.time for b in bars]
    f = _sma(closes, fast)
    s = _sma(closes, slow)

    equity = capital
    bh_equity = capital
    position = 0.0  # shares held
    cash = capital
    curve: list[dict] = []
    trades = 0
    wins = 0
    entry_price = 0.0
    peak = capital
    max_dd = 0.0
    bh_shares = capital / closes[slow]

    for i in range(slow, len(bars)):
        price = closes[i]
        # Decide off YESTERDAY's crossover state (f[i-1]/s[i-1], both fully known
        # before today opens), not today's (f[i]/s[i] — that SMA includes today's
        # own close, so trading into it at today's close would mean knowing the
        # crossover confirmed *before* today's bar actually finished forming).
        long_signal = f[i - 1] is not None and s[i - 1] is not None and f[i - 1] > s[i - 1]

        if long_signal and position == 0:
            position = cash / price
            cash = 0.0
            entry_price = price
            trades += 1
        elif not long_signal and position > 0:
            cash = position * price
            if price > entry_price:
                wins += 1
            position = 0.0

        equity = cash + position * price
        bh_equity = bh_shares * price
        peak = max(peak, equity)
        max_dd = max(max_dd, (peak - equity) / peak)
        curve.append({"time": times[i], "value": round(equity, 2),
                      "buyhold": round(bh_equity, 2)})

    # close out
    if position > 0:
        equity = position * closes[-1]
        if closes[-1] > entry_price:
            wins += 1

    rets = [curve[i]["value"] / curve[i - 1]["value"] - 1 for i in range(1, len(curve))]
    mean = sum(rets) / len(rets) if rets else 0
    var = sum((r - mean) ** 2 for r in rets) / len(rets) if rets else 0
    sharpe = (mean / math.sqrt(var) * math.sqrt(252)) if var > 0 else 0
    years = max((times[-1] - times[slow]) / (365 * 86400), 1e-9)
    cagr = (equity / capital) ** (1 / years) - 1
    bh_return = bh_equity / capital - 1

    return {
        "symbol": symbol, "fast": fast, "slow": slow, "capital": capital,
        "final_equity": round(equity, 2),
        "total_return_pct": round((equity / capital - 1) * 100, 2),
        "buyhold_return_pct": round(bh_return * 100, 2),
        "cagr_pct": round(cagr * 100, 2),
        "sharpe": round(sharpe, 2),
        "max_drawdown_pct": round(max_dd * 100, 2),
        "trades": trades, "win_rate_pct": round(wins / trades * 100, 1) if trades else 0,
        "curve": curve,
    }
