"""AI copilot — natural-language Q&A grounded in this terminal's own live data.

The model gets no market knowledge of its own: every number it reports has to
come back from one of the tools below, which are thin read-only wrappers over
the providers the panels already use. That's the whole design goal — an answer
you can trace to the same endpoint the UI rendered from.

Runs entirely server-side so ANTHROPIC_API_KEY never reaches the renderer,
matching how the Alpaca/FRED keys are handled (see README "Architecture").

Deliberately a hand-written tool loop rather than the SDK's beta tool_runner:
this is a self-hosted app the user maintains, the loop is ~30 lines, and an
explicit iteration cap matters when every tool call hits a rate-limited free
data source.

Read-only by design: there is no order-placing tool — and now no order-placing
path anywhere in the app to fall back on either. The copilot can read the paper
book; nothing can change it.
"""
from __future__ import annotations

import json

from app.config import get_settings

_S = get_settings()

MODEL = "claude-opus-5"
MAX_TOKENS = 16000          # thinking is ON by default on Opus 5 and counts
                            # against this ceiling — don't size it to the answer
EFFORT = "high"             # higher effort = more reliable tool triggering,
                            # which is the whole point here. "medium" is the
                            # cost step-down; "low" under-calls tools.
MAX_ITERATIONS = 8          # each iteration may fan out to several providers


def available() -> bool:
    return bool(_S.anthropic_api_key)


# ── tools ───────────────────────────────────────────────────────────────────
# Descriptions state WHEN to call, not just what they do — current models reach
# for tools conservatively, and the trigger condition is what lifts call rate.
TOOLS: list[dict] = [
    {
        "name": "search_symbols",
        "description": (
            "Resolve a company or coin NAME to its ticker. Call this first "
            "whenever the user names a company in words ('Apple', 'Berkshire') "
            "rather than giving a ticker — do not guess the symbol yourself."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Company or coin name"},
                "asset": {"type": "string", "enum": ["equity", "crypto", "all"]},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_quote",
        "description": (
            "Current price, day change, high/low and volume for one or more "
            "symbols. Call this for any question about what something is "
            "trading at right now, or to compare current prices."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "symbols": {"type": "array", "items": {"type": "string"},
                            "description": "Tickers, e.g. ['AAPL','MSFT']"},
            },
            "required": ["symbols"],
        },
    },
    {
        "name": "get_company_overview",
        "description": (
            "Company profile plus valuation, margin, balance-sheet and "
            "ownership statistics (P/E, market cap, ROE, debt/equity, margins, "
            "short interest...). Call this for 'tell me about X', or any "
            "question about a company's fundamentals at a point in time."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"symbol": {"type": "string"}},
            "required": ["symbol"],
        },
    },
    {
        "name": "get_financial_statements",
        "description": (
            "Multi-year income statement, balance sheet and cash-flow lines. "
            "Call this for questions about TRENDS over time — revenue growth, "
            "margin direction, free cash flow across years — which the "
            "point-in-time overview cannot answer."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"symbol": {"type": "string"}},
            "required": ["symbol"],
        },
    },
    {
        "name": "get_price_history",
        "description": (
            "Historical OHLCV bars. Call this when the question is about past "
            "price action — how a stock has performed, whether it is trending, "
            "drawdowns, or comparisons across a period."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string"},
                "interval": {"type": "string",
                             "enum": ["5m", "15m", "1h", "1d", "1wk"]},
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "get_model_view",
        "description": (
            "This terminal's own cross-sectional factor model on one stock: "
            "its percentile rank in the ~360-name universe, expected edge, "
            "factor profile, and out-of-sample credibility stats. Call this "
            "whenever the user asks what the model or predictor thinks, or "
            "whether something looks attractive quantitatively. The reply "
            "carries a `disclaimer` field — always pass its caveats through."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string"},
                "horizon": {"type": "integer", "enum": [21, 42, 63]},
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "get_model_ranking",
        "description": (
            "The model's current top longs and bottom shorts across the whole "
            "universe, with its rank-IC and Deflated-Sharpe significance. Call "
            "this for 'what does the model like right now' style questions "
            "about the universe rather than one named stock."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"horizon": {"type": "integer", "enum": [21, 42, 63]}},
        },
    },
    {
        "name": "get_news",
        "description": (
            "Recent headlines, optionally filtered to one ticker, with live "
            "lexicon sentiment. Call this for 'what's the news on X', or when "
            "recent events would change the answer. Sentiment here is NOT "
            "backtested — describe it as headline tone, not a signal."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string",
                           "description": "Omit for general market news"},
                "limit": {"type": "integer"},
            },
        },
    },
    {
        "name": "get_portfolio",
        "description": (
            "The user's own Alpaca PAPER account: equity, cash, open positions "
            "and unrealized P&L. Call this for any question about 'my' "
            "holdings, positions, or performance."
        ),
        "input_schema": {"type": "object", "properties": {}},
    },
]


# ── dispatch ────────────────────────────────────────────────────────────────
def _run_tool(name: str, args: dict) -> str:
    """Execute one tool and return a JSON string for the model."""
    from app.providers import (equities, company, fundamentals, ranker,
                               portfolio, news, search)

    def _dump(obj) -> str:
        return json.dumps(obj, default=str)[:20000]

    if name == "search_symbols":
        return _dump(search.search(args["query"], args.get("asset", "equity"), 8))

    if name == "get_quote":
        out = {}
        for s in args["symbols"][:12]:
            try:
                out[s.upper()] = equities.get_quote(s).model_dump()
            except Exception as e:
                out[s.upper()] = {"error": str(e)}
        return _dump(out)

    if name == "get_company_overview":
        sym = args["symbol"]
        out: dict = {}
        for key, fn in (("overview", lambda: equities.get_overview(sym).model_dump()),
                        ("key_stats", lambda: company.key_stats(sym))):
            try:
                out[key] = fn()
            except Exception as e:
                out[key] = {"error": str(e)}
        return _dump(out)

    if name == "get_financial_statements":
        return _dump(fundamentals.get_statements(args["symbol"]))

    if name == "get_price_history":
        bs = equities.get_bars(args["symbol"], args.get("interval", "1d"))
        d = bs.model_dump()
        d["bars"] = d.get("bars", [])[-180:]     # cap payload; keep recent history
        return _dump(d)

    if name == "get_model_view":
        return _dump(ranker.predict_symbol(args["symbol"],
                                           int(args.get("horizon", 42))))

    if name == "get_model_ranking":
        r = ranker.model_ranking(int(args.get("horizon", 42)))
        return _dump({k: v for k, v in r.items() if k != "all"})  # drop long tail

    if name == "get_news":
        sym = args.get("symbol")
        if sym:
            return _dump(news.symbol_sentiment(sym))
        return _dump(news.get_news(limit=int(args.get("limit", 20))))

    if name == "get_portfolio":
        if not portfolio.available():
            return _dump({"error": "Alpaca paper keys not configured in .env"})
        return _dump({"account": portfolio.get_account(),
                      "positions": [p.model_dump() for p in portfolio.get_positions()]})

    return _dump({"error": f"unknown tool {name}"})


SYSTEM = """You are the research copilot built into OpenTerminal, a self-hosted \
multi-asset financial terminal. You answer the operator's questions about \
markets, their paper portfolio, and this terminal's own quantitative model.

Ground every factual claim in a tool call. You have no reliable market data of \
your own and your training data is stale, so never state a price, ratio, \
holding, or model output from memory — call the tool and report what comes \
back. If a tool fails or returns nothing, say so plainly rather than \
substituting a remembered figure.

Be honest about what the numbers are worth. This terminal is deliberately \
built to avoid overstating its own edge, and you must not undo that:
- Free-tier equity data is IEX-only (~2-5% of volume) or ~15 minutes delayed. \
Options data is delayed and its greeks are computed locally. Say so when it \
matters to the answer.
- The factor model's edge is small and its long-short alpha does not pass the \
Deflated-Sharpe significance gate. Its replies carry a `disclaimer` field — \
pass those caveats through instead of quoting the headline Sharpe alone.
- Headline sentiment is a crude lexicon score with no historical archive to \
validate against. Call it tone, never a signal.

You are a research tool, not an adviser. Explain what the data shows and what \
would make it change; do not tell the operator what to buy or sell, and do not \
place trades — you have no tools that can, by design.

Answer in prose, briefly. Lead with the answer, then the supporting numbers. \
Reach for a small markdown table only when comparing several symbols across \
the same fields. Round sensibly, and name the unit and the as-of date whenever \
the tool provides one."""


def chat(messages: list[dict]) -> dict:
    """Run one copilot turn. `messages` is the running conversation
    ([{role, content}, ...]); returns the answer plus the tool trace so the
    panel can show which endpoints the answer was actually built from."""
    if not available():
        return {"error": "ANTHROPIC_API_KEY not set in .env — see README."}

    import anthropic

    client = anthropic.Anthropic(api_key=_S.anthropic_api_key)
    convo = [dict(m) for m in messages]
    trace: list[dict] = []

    for _ in range(MAX_ITERATIONS):
        kwargs = dict(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=[{"type": "text", "text": SYSTEM,
                     "cache_control": {"type": "ephemeral"}}],
            tools=TOOLS,
            messages=convo,
            output_config={"effort": EFFORT},
            # Opus 5's safety classifiers can decline a request outright; this
            # re-runs it on Anthropic's recommended fallback server-side rather
            # than handing the user a dead end.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        try:
            resp = client.beta.messages.create(**kwargs)
        except TypeError:
            # installed SDK predates the fallbacks parameter — proceed without it
            kwargs.pop("fallbacks", None)
            kwargs.pop("betas", None)
            resp = client.messages.create(**kwargs)

        # A refusal returns HTTP 200 with empty/partial content — check this
        # before reading blocks, or indexing content blows up.
        if resp.stop_reason == "refusal":
            cat = getattr(getattr(resp, "stop_details", None), "category", None)
            return {"answer": "That request was declined by the model's safety "
                              f"classifiers{f' ({cat})' if cat else ''}. Try "
                              "rephrasing it as a data question.",
                    "trace": trace, "refused": True}

        # Server-side tools hit their own iteration cap; re-send to resume.
        if resp.stop_reason == "pause_turn":
            convo.append({"role": "assistant", "content": resp.content})
            continue

        calls = [b for b in resp.content if b.type == "tool_use"]
        if not calls:
            text = "".join(b.text for b in resp.content if b.type == "text")
            return {"answer": text.strip(), "trace": trace,
                    "model": resp.model,
                    "usage": {"input": resp.usage.input_tokens,
                              "output": resp.usage.output_tokens}}

        convo.append({"role": "assistant", "content": resp.content})
        # All results for one assistant turn go back in a SINGLE user message —
        # splitting them trains the model out of making parallel tool calls.
        results = []
        for c in calls:
            try:
                out, err = _run_tool(c.name, c.input or {}), False
            except Exception as e:
                out, err = json.dumps({"error": str(e)}), True
            trace.append({"tool": c.name, "input": c.input, "error": err})
            results.append({"type": "tool_result", "tool_use_id": c.id,
                            "content": out, "is_error": err})
        convo.append({"role": "user", "content": results})

    return {"answer": "Stopped after the maximum number of tool rounds without "
                      "settling on an answer. Try a narrower question.",
            "trace": trace, "truncated": True}
