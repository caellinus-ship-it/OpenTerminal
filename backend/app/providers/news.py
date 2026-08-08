"""Aggregated financial news from many free RSS/Atom feeds (no key).

Fetched in parallel, de-duped, lightly ticker-tagged, category-labeled.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

import httpx

from app.cache.store import memory
from app.models.schemas import NewsItem
from app.providers import sentiment, tickers

# (source name, url, category)
_FEEDS = [
    ("CNBC", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114", "markets"),
    ("CNBC Markets", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=20910258", "markets"),
    ("CNBC Finance", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664", "markets"),
    ("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories", "markets"),
    ("MarketWatch RT", "https://feeds.content.dowjones.io/public/rss/mw_realtimeheadlines", "markets"),
    ("MarketWatch Pulse", "https://feeds.content.dowjones.io/public/rss/mw_marketpulse", "markets"),
    ("Yahoo Finance", "https://finance.yahoo.com/news/rssindex", "markets"),
    ("Nasdaq", "https://www.nasdaq.com/feed/rssoutbound?category=Markets", "markets"),
    ("Seeking Alpha", "https://seekingalpha.com/feed.xml", "markets"),
    ("Investing.com", "https://www.investing.com/rss/news_25.rss", "markets"),
    ("NYT Business", "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml", "general"),
    ("NYT Economy", "https://rss.nytimes.com/services/xml/rss/nyt/Economy.xml", "macro"),
    ("FT", "https://www.ft.com/rss/home", "general"),
    ("Guardian Business", "https://www.theguardian.com/uk/business/rss", "general"),
    ("BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml", "general"),
    ("SEC Press", "https://www.sec.gov/news/pressreleases.rss", "regulatory"),
    ("Federal Reserve", "https://www.federalreserve.gov/feeds/press_all.xml", "macro"),
    ("CoinDesk", "https://www.coindesk.com/arc/outboundfeeds/rss/", "crypto"),
    ("Cointelegraph", "https://cointelegraph.com/rss", "crypto"),
    ("Decrypt", "https://decrypt.co/feed", "crypto"),
]

_HEADERS = {"User-Agent": "Mozilla/5.0 (OpenTerminal personal research)"}


def _tag_tickers(title: str) -> list[str]:
    """Company-name + validated-symbol resolution (see providers/tickers.py).
    Falls back to no tags rather than guessing if the asset list is unavailable."""
    try:
        return tickers.tag(title)
    except Exception:
        return []


def _text(el, *names):
    for n in names:
        v = el.findtext(n)
        if v:
            return v.strip()
    # Atom link is an attribute
    for child in el:
        if child.tag.endswith("link") and child.get("href"):
            return child.get("href")
    return ""


def _parse_feed(name: str, category: str, xml: str) -> list[NewsItem]:
    out: list[NewsItem] = []
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return out
    # RSS <item> and Atom <entry>
    entries = list(root.iter("item")) or [e for e in root.iter() if e.tag.endswith("entry")]
    for item in entries:
        title = _text(item, "title")
        # link: RSS <link> text, Atom <link href>
        link = ""
        lt = item.findtext("link")
        if lt and lt.strip():
            link = lt.strip()
        else:
            for ch in item:
                if ch.tag.endswith("link") and ch.get("href"):
                    link = ch.get("href"); break
        if not title or not link:
            continue
        summary = _text(item, "description", "summary") or _text(item, "{http://www.w3.org/2005/Atom}summary")
        pub = _text(item, "pubDate", "published", "updated", "{http://purl.org/dc/elements/1.1/}date")
        out.append(NewsItem(
            title=title, source=name, url=link,
            published=pub or None, summary=(summary[:280] or None),
            # tag on title + summary: measurably better recall than title alone
            # now that name resolution is precision-guarded (tickers.py)
            tickers=_tag_tickers(f"{title} {summary[:280]}"),
        ))
    return out


def _fetch(client: httpx.Client, feed) -> list[NewsItem]:
    name, url, cat = feed
    try:
        r = client.get(url)
        r.raise_for_status()
        items = _parse_feed(name, cat, r.text)
        for it in items:
            it.tickers = it.tickers  # noop keep
        # stash category on the model via tickers? No — add attr
        for it in items:
            setattr(it, "_category", cat)
        return items
    except Exception:
        return []


def get_news(limit: int = 120, category: str | None = None) -> list[dict]:
    def produce() -> list[dict]:
        items: list[NewsItem] = []
        with httpx.Client(timeout=8.0, headers=_HEADERS, follow_redirects=True) as c:
            with ThreadPoolExecutor(max_workers=12) as ex:
                for res in ex.map(lambda f: _fetch(c, f), _FEEDS):
                    items.extend(res)
        seen, deduped = set(), []
        for it in items:
            k = it.title.lower()[:80]
            if k in seen:
                continue
            seen.add(k)
            d = it.model_dump()
            d["category"] = getattr(it, "_category", "markets")
            sc, n_hits = sentiment.score_detail(f"{it.title} {it.summary or ''}")
            d["sentiment"], d["sentiment_hits"] = sc, n_hits
            deduped.append(d)
        return deduped

    allitems = memory.cached("news:agg", 45, produce)
    if category and category != "all":
        allitems = [x for x in allitems if x.get("category") == category]
    return allitems[:limit]


def categories() -> list[str]:
    return ["all", "markets", "crypto", "macro", "general", "regulatory"]


def symbol_sentiment(symbol: str) -> dict:
    """Live headline-sentiment summary for one ticker — see providers/sentiment.py
    for why this is deliberately NOT part of the backtested factor model.

    Scans the WHOLE aggregated feed, not a truncated slice: `get_news`'s limit
    cuts from the tail, which drops the later-listed feeds (Seeking Alpha,
    Investing.com, NYT...) — with limit=200 that silently zeroed out symbols
    whose only coverage lived in those feeds."""
    return sentiment.symbol_sentiment(symbol, get_news(limit=10_000))
