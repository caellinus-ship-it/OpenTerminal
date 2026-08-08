"""Resolve company mentions in free text -> tickers.

Replaces the old `\\b[A-Z]{2,5}\\b` regex in news.py, which tagged ~19% of
articles and was ~50% junk (APY, HELOC, AWS, ECB, FIFA, CNN, UAE) while
matching *zero* articles for TSLA/AAPL/NVDA/MSFT/AMZN — real headlines say
"Tesla" and "Apple", not "TSLA" and "AAPL".

Two passes, both precision-first (a wrong tag is worse than a missing one,
because tags drive the per-symbol sentiment rollup):
  1. company NAME -> symbol, via an n-gram lookup over Alpaca's asset list
     with corporate boilerplate stripped ("Tesla, Inc. Common Stock" -> "tesla")
  2. explicit UPPERCASE ticker tokens, but only when the token is a real
     tradable symbol AND not a known non-ticker acronym.

Names that are ordinary English words/phrases are dropped from the map — a
SPAC literally named "General Purpose Acquisition Corp" must not tag every
headline containing "general purpose".
"""
from __future__ import annotations

import re

from app.cache.store import memory

# Share-class / entity boilerplate to strip off the end of a listed name.
_BOILER = re.compile(
    r"\b("
    r"common stock|ordinary shares?|class [a-z]|series [a-z]|depositary shares?|"
    r"american depositary shares?|adr|units?|warrants?|rights?|notes?|"
    r"preferred stock|incorporated|corporation|company|holdings?|group|"
    r"limited|inc|corp|co|ltd|plc|llc|lp|nv|sa|ag|se|trust|the"
    r")\b\.?", re.I)
_PUNCT = re.compile(r"[^a-z0-9&\s]")
_WS = re.compile(r"\s+")

# Cleaned names that collide with words financial prose uses constantly, so
# name-matching them produces mostly false tags. Each was observed misfiring:
# "price target"/"target date fund" -> TGT, "booking revenue" -> BKNG,
# "progressive tax" -> PGR. Some are artifacts of stripping entity boilerplate
# ("Northern Trust" -> "northern", "Southern Company" -> "southern"). These
# tickers can still be tagged when a headline writes the symbol explicitly.
_AMBIGUOUS_NAMES = {
    "target", "booking", "progressive", "northern", "southern", "dover",
    "mosaic", "snap", "carnival",
}

# Instruments whose "name" is descriptive, not a company people write about.
_SKIP_NAME = re.compile(r"\b(etf|etn|fund|index|acquisition|spac|bitcoin|ishares|"
                        r"spdr|vanguard|proshares|direxion|invesco)\b", re.I)

# Cleaned names that are ordinary English — never safe to match on.
_ENGLISH = {
    "a", "on", "up", "down", "in", "out", "so", "at", "by", "for", "it", "we",
    "you", "new", "now", "one", "two", "open", "close", "high", "low", "big",
    "best", "first", "next", "real", "true", "good", "great", "fast", "smart",
    "power", "energy", "global", "general", "national", "american", "united",
    "international", "world", "future", "value", "growth", "income", "capital",
    "market", "markets", "money", "bank", "trust", "core", "prime", "select",
    "premier", "advantage", "alliance", "summit", "horizon", "pioneer",
    "liberty", "freedom", "eagle", "phoenix", "atlas", "apex", "vector",
    "matrix", "origin", "genesis", "legacy", "heritage", "sterling", "crown",
    "sunrise", "sunset", "star", "moon", "sun", "north", "south", "east",
    "west", "central", "pacific", "atlantic", "gateway", "bridge", "anchor",
    "beacon", "compass", "keystone", "cornerstone", "milestone", "landmark",
    "general purpose", "ideal", "target date", "safety", "shield", "guard",
    "life", "health", "home", "house", "build", "grow", "rise", "peak",
    "sky", "cloud", "wave", "flow", "pulse", "spark", "flash", "bolt",
    "arrow", "point", "line", "square", "circle", "cube", "prism", "focus",
    "clear", "bright", "vivid", "swift", "rapid", "direct", "express",
}


def _clean_name(name: str) -> str:
    n = name.lower()
    n = n.replace(".com", " ")           # Amazon.com -> amazon
    n = _BOILER.sub(" ", n)
    n = _PUNCT.sub(" ", n)
    return _WS.sub(" ", n).strip()


def _relevant_symbols() -> set[str]:
    """Companies this terminal actually tracks — the ~360-name liquid research
    universe plus the defensive/trend ETF sleeves. Deliberately NOT all 13k
    listings: the long tail is full of obscure names like "Here", "Bill",
    "Post" and "Team" that are ordinary English words, and matching those
    produced more false tags than real ones."""
    from app.providers.universe import UNIVERSE, DEFENSIVE, TREND
    return set(UNIVERSE) | set(DEFENSIVE) | set(TREND)


def _name_map() -> dict[str, str]:
    """cleaned company name -> ticker. Cached 24h alongside the asset list."""
    def produce() -> dict[str, str]:
        from app.providers import search
        keep = _relevant_symbols()
        out: dict[str, str] = {}
        for row in search._equity_universe():
            sym, raw = row["symbol"], (row["name"] or "")
            if sym not in keep:
                continue
            if not raw or _SKIP_NAME.search(raw):
                continue
            n = _clean_name(raw)
            if not n or n in _ENGLISH or n in _AMBIGUOUS_NAMES:
                continue
            if len(n) < 4 or len(n.split()) > 4:
                continue
            if n.isdigit():
                continue
            prev = out.get(n)
            # collision: prefer the plain common-stock symbol (shortest, no dot)
            if prev is None or (len(sym), "." in sym) < (len(prev), "." in prev):
                out[n] = sym
        return out
    return memory.cached("tickers:namemap", 86400, produce)


def _real_symbols() -> set[str]:
    def produce() -> set[str]:
        from app.providers import search
        return {r["symbol"] for r in search._equity_universe()}
    return memory.cached("tickers:symbolset", 86400, produce)


# Uppercase tokens that are real tickers but almost never mean the company
# in a news headline (AT&T's "AT", Amazon's cloud "AWS", macro acronyms...).
_ACRONYM_STOP = {
    "AT", "IT", "BE", "SO", "GO", "ON", "OR", "IF", "AN", "AM", "PM", "AI",
    "AWS", "APY", "APR", "CD", "CDS", "ECB", "PMI", "CPI", "GDP", "FED", "FOMC",
    "SEC", "IRS", "DOJ", "FTC", "FDA", "EPA", "IPO", "ETF", "ESG", "AGM", "EPS",
    "CEO", "CFO", "COO", "CTO", "CIO", "USA", "USD", "EUR", "GBP", "JPY", "UAE",
    "UK", "US", "EU", "UN", "NATO", "OPEC", "CNN", "BBC", "NYT", "WSJ", "FT",
    "NYSE", "AMEX", "OTC", "SPAC", "REIT", "LLC", "LP", "PLC", "INC", "CORP",
    "HELOC", "IRA", "HSA", "ROTH", "SNAP",  # SNAP: usually the benefit program
    "FIFA", "NBA", "NFL", "MLB", "NHL", "TV", "PC", "VR", "AR", "EV", "OS",
    "Q1", "Q2", "Q3", "Q4", "YOY", "QOQ", "TTM", "YTD", "MOEX", "IDEAL",
}
_UPPER_RE = re.compile(r"\b([A-Z]{2,5})\b")
_TOKEN_RE = re.compile(r"[a-z0-9&]+")


def tag(text: str, limit: int = 4) -> list[str]:
    """Tickers mentioned in `text`, by company name or explicit symbol."""
    if not text:
        return []
    found: list[str] = []

    # --- pass 1: company names via n-gram lookup (longest match wins) ---
    nmap = _name_map()
    toks = _TOKEN_RE.findall(text.lower())
    i = 0
    while i < len(toks):
        for n in (4, 3, 2, 1):
            if i + n > len(toks):
                continue
            gram = " ".join(toks[i:i + n])
            sym = nmap.get(gram)
            if sym:
                if sym not in found:
                    found.append(sym)
                i += n
                break
        else:
            i += 1
            continue

    # --- pass 2: explicit uppercase tickers ---
    real = _relevant_symbols()
    for m in _UPPER_RE.findall(text):
        if m in _ACRONYM_STOP or m not in real:
            continue
        if m not in found:
            found.append(m)

    return found[:limit]
