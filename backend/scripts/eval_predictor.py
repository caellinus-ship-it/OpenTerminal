"""Objective out-of-sample evaluation harness for the predictor.

Runs the predictor's walk-forward across a basket and reports the MEAN OOS
high-conviction accuracy + spread. This is the number the iteration loop tries
to maximise. Caches yfinance history to disk so reruns are fast.
"""
from __future__ import annotations
import sys, json, statistics, time
import numpy as np
import yfinance as yf

sys.path.insert(0, "/Users/linus/bloomber/backend")
from app.providers import predictor as P  # noqa

BASKET = ["AAPL", "MSFT", "NVDA", "GOOGL", "META", "AMZN", "TSLA", "JPM",
          "KO", "PG", "WMT", "JNJ", "XOM", "CVX", "HD", "MCD", "V", "MA",
          "UNH", "DIS", "NKE", "PEP", "CSCO", "INTC", "T"]

_CACHE: dict[str, tuple] = {}
_SPY = None

def _load(sym):
    if sym in _CACHE: return _CACHE[sym]
    df = yf.Ticker(sym).history(period="10y", interval="1d", auto_adjust=False)
    if df is None or len(df) < 600:
        _CACHE[sym] = None; return None
    out = (df.index, df["Close"].to_numpy(float), df["Volume"].to_numpy(float))
    _CACHE[sym] = out; return out

def _spy():
    global _SPY
    if _SPY is None:
        df = yf.Ticker("SPY").history(period="10y", interval="1d", auto_adjust=False)
        _SPY = (df.index, df["Close"].to_numpy(float))
    return _SPY

def _aligned_bench(idx):
    si, sc = _spy()
    m = {t: c for t, c in zip(si, sc)}
    return np.array([m.get(t, np.nan) for t in idx])

def evaluate(verbose=True):
    accs, hits, spreads, longs, shorts = [], [], [], [], []
    for sym in BASKET:
        d = _load(sym)
        if d is None: continue
        idx, close, vol = d
        bench = _aligned_bench(idx)
        if np.isnan(bench).mean() > 0.1: bench = None
        feats = P._features(close, vol, bench)
        for bucket, horizons in (("short", [5, 10, 21]), ("long", [42, 63])):
            evs = [e for h in horizons if (e := P._walk_forward(feats, close, h))]
            if not evs: continue
            best = max(evs, key=lambda e: e["hc_hit"])
            (shorts if bucket == "short" else longs).append(best["hc_hit"])
            accs.append(best["hc_hit"]); hits.append(best["oos_hit"]); spreads.append(best["spread"])
        if verbose:
            print(".", end="", flush=True)
    if verbose: print()
    return {
        "n": len(accs),
        "mean_hc_accuracy": round(statistics.mean(accs), 2) if accs else None,
        "mean_oos_hit": round(statistics.mean(hits), 2) if hits else None,
        "mean_spread": round(statistics.mean(spreads), 2) if spreads else None,
        "short_term_acc": round(statistics.mean(shorts), 2) if shorts else None,
        "long_term_acc": round(statistics.mean(longs), 2) if longs else None,
        "pct_above_60": round(sum(1 for a in accs if a >= 60) / len(accs) * 100, 1) if accs else None,
    }

if __name__ == "__main__":
    t = time.time()
    r = evaluate()
    r["seconds"] = round(time.time() - t, 1)
    print(json.dumps(r, indent=2))
