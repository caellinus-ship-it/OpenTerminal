"""Lexicon-based headline sentiment — a live, $0/month signal (no LLM/API key).

Deliberately NOT wired into the walk-forward cross-sectional engine
(xsection.py / model.py): those factors are backtestable because yfinance
gives 10y of point-in-time OHLCV, but the free RSS feeds this project uses
(news.py) only expose TODAY's headlines — there's no historical news archive
to compute a real walk-forward IC against. Faking a "backtested" history by
applying today's lexicon retroactively would be exactly the kind of
manufactured-Sharpe dishonesty the rest of this codebase goes out of its way
to avoid (see validation.py, sleeves.py's docstrings). So this is surfaced
everywhere as a live-only, non-backtested overlay — informational, not a
scored/ranked factor.

Simple bag-of-words scoring: count finance-domain positive/negative term
hits per headline (+ light negation handling: "not", "no", "n't", "without",
"fails to" flip the next term's polarity), normalized to [-1, 1].
"""
from __future__ import annotations

import re

# Single tokens only — scoring tokenizes, so a multi-word entry like
# "beat estimates" could never match and would be silently dead weight.
# Deliberately EXCLUDED as too polysemous for headline text (each was
# observed misfiring): "up"/"down" ("stacking up", "down the road" — bare
# "up" alone scored a story about a dangerous hack as maximally bullish),
# "cut"/"cuts" (a rate cut is bullish, job cuts bearish — opposite signs),
# "fine" (adjective vs. penalty), "risk"/"risks" (neutral finance vocabulary),
# "volatility" (a descriptor, not a direction), "top" (as in "top stories").
_POS = {
    "beat", "beats", "beating", "surge", "surges", "surged", "surging",
    "rally", "rallies", "rallied", "soar", "soars", "soared", "jump", "jumps",
    "jumped", "gain", "gains", "gained", "rise", "rises", "risen", "rising",
    "rose", "climb", "climbs", "climbed", "upgrade", "upgraded", "upgrades",
    "outperform", "outperforms", "outperformed", "bullish", "record",
    "strong", "stronger", "strength", "growth", "grew", "grows", "growing",
    "profit", "profits", "profitable", "expand", "expands", "expanded",
    "expansion", "boom", "booming", "rebound", "rebounds", "rebounded",
    "recovery", "recovers", "recovered", "optimism", "optimistic", "upbeat",
    "boost", "boosts", "boosted", "breakthrough", "innovative", "innovation",
    "exceeds", "exceeded", "raise", "raises", "raised", "wins", "won",
    "winning", "success", "successful", "positive", "improve", "improves",
    "improved", "improving", "higher", "surpasses", "surpassed",
    "milestone", "momentum", "resilient", "resilience", "robust", "outpaced",
}
_NEG = {
    "miss", "misses", "missed", "plunge", "plunges", "plunged", "slump",
    "slumps", "slumped", "tumble", "tumbles", "tumbled", "sink", "sinks",
    "sank", "sunk", "fall", "falls", "fell", "fallen", "falling", "drop",
    "drops", "dropped", "decline", "declines", "declined", "downgrade",
    "downgraded", "downgrades", "underperform", "underperforms", "bearish",
    "weak", "weaker", "weakness", "loss", "losses", "losing", "lost",
    "layoff", "layoffs", "recession", "crash", "downbeat", "slid", "slide",
    "crashes", "crashed", "selloff", "rout", "warns", "warning",
    "warned", "concern", "concerns", "concerned", "risky", "disappointing",
    "lawsuit", "sues", "sued", "suing", "investigation", "probe", "fraud",
    "scandal", "bankrupt", "bankruptcy", "default", "delisted",
    "delisting", "fired", "fires", "resign", "resigns", "resigned",
    "resignation", "fraudulent", "penalty", "fined", "fears",
    "fear", "turmoil", "volatile", "slowdown", "shrink", "recall",
    "shrinks", "shrank", "contraction", "struggling", "struggle",
    "struggles", "lower", "plummet", "plummets", "plummeted", "halted",
}
_NEGATORS = {"not", "no", "never", "without", "n't", "fails", "failed", "failing"}

_WORD_RE = re.compile(r"[a-z']+")


def score_detail(text: str | None) -> tuple[float | None, int]:
    """(score in [-1,1], n_lexicon_hits). Score is the mean polarity of the
    matched terms, shrunk by hits/(hits+1) so a single generic hit can't claim
    maximal conviction — one stray "growth" in a privacy op-ed was scoring
    +1.0 before this. None when nothing matched (no sentiment claim made)."""
    if not text:
        return None, 0
    words = _WORD_RE.findall(text.lower())
    if not words:
        return None, 0
    hits = 0
    score = 0.0
    negate_next = False
    for w in words:
        if w in _NEGATORS:
            negate_next = True
            continue
        pol = 1 if w in _POS else -1 if w in _NEG else 0
        if pol:
            hits += 1
            score += -pol if negate_next else pol
        negate_next = False
    if hits == 0:
        return None, 0
    mean = score / hits
    shrunk = mean * (hits / (hits + 1.0))       # confidence shrinkage
    return max(-1.0, min(1.0, round(shrunk, 3))), hits


def score_text(text: str | None) -> float | None:
    return score_detail(text)[0]


def bucket(score: float | None, hits: int = 2) -> str:
    """Directional call needs BOTH a clear score and >=2 lexicon hits — one
    matched word is too thin to label a whole article bullish or bearish."""
    if score is None or hits < 2:
        return "neutral"
    if score >= 0.25:
        return "bullish"
    if score <= -0.25:
        return "bearish"
    return "neutral"


def symbol_sentiment(symbol: str, articles: list[dict]) -> dict:
    """Aggregate sentiment for one symbol from an already-fetched, already-
    scored news list (each item has `tickers` and `sentiment`)."""
    symbol = symbol.upper()
    hits = [a for a in articles if symbol in (a.get("tickers") or [])
            and a.get("sentiment") is not None]
    if not hits:
        return {"symbol": symbol, "score": None, "bucket": "neutral",
                "n_articles": 0, "bullish": 0, "bearish": 0, "neutral": 0,
                "headlines": [],
                "disclaimer": "Live headline sentiment only — free RSS feeds "
                              "have no historical archive, so this is NOT "
                              "walk-forward backtested and isn't part of the "
                              "ranked factor model. Informational, not a "
                              "trading signal on its own."}
    scores = [a["sentiment"] for a in hits]
    mean = sum(scores) / len(scores)
    # aggregate confidence comes from the article count, not any one headline
    agg_bucket = bucket(mean, hits=2 if len(hits) >= 2 else 1)
    def _b(a):
        return bucket(a["sentiment"], a.get("sentiment_hits", 0))
    return {
        "symbol": symbol, "score": round(mean, 3), "bucket": agg_bucket,
        "n_articles": len(hits),
        "bullish": sum(1 for a in hits if _b(a) == "bullish"),
        "bearish": sum(1 for a in hits if _b(a) == "bearish"),
        "neutral": sum(1 for a in hits if _b(a) == "neutral"),
        "headlines": [
            {"title": a["title"], "source": a["source"], "url": a["url"],
             "sentiment": a["sentiment"], "bucket": _b(a)}
            for a in sorted(hits, key=lambda a: abs(a["sentiment"]), reverse=True)[:8]
        ],
        "disclaimer": "Live headline sentiment only — free RSS feeds have no "
                      "historical archive, so this is NOT walk-forward "
                      "backtested and isn't part of the ranked factor model. "
                      "Informational, not a trading signal on its own.",
    }
