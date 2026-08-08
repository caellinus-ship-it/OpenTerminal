# Project Brief for Claude Code — "OpenTerminal": a self-hosted, free Bloomberg-style terminal

> Paste this whole document into Claude Code as the opening prompt. It is written to be handed to you (Claude Code) directly. Read it fully, ask me the **Kickoff Questions** at the bottom before writing code, then propose a plan before scaffolding.

---

## 1. Mission

Build a **sleek, standalone desktop application** that functions as a personal, multi-asset financial terminal — a "Bloomberg Terminal at home" — that runs entirely on my computer and uses **only free data sources**. It must cover **US stocks & ETFs, options, crypto, forex, fixed income/bonds, and macro + news + filings**, presented in a fast, dark, multi-panel dashboard with a Bloomberg-style command bar.

The software is the easy part; the value is in stitching together the best *free* data per asset class and presenting it cleanly. Optimize for: (1) breadth of free data, (2) a genuinely polished UI, (3) honesty about data quality (clearly label real-time vs delayed vs end-of-day), and (4) a clean, extensible architecture I can grow over time.

---

## 2. Hard constraints & principles

- **$0/month data budget.** Use only free tiers and free public APIs. Never pick a paid provider. Where a free key is required (Alpaca, Finnhub, FRED, Tiingo free, etc.), read it from a local `.env` and document exactly how to get each key.
- **Runs locally, single user.** No cloud deployment, no multi-tenant auth. Everything on my machine.
- **Honesty over illusion.** Each data panel must show a freshness badge: `LIVE`, `~15m DELAYED`, `EOD`, or `IEX-only (~2-5% vol)`. Never present delayed data as real-time.
- **Privacy.** No telemetry. API keys never leave my machine.
- **Extensible.** New asset classes / data sources should be addable as modules without touching the core.
- **Don't over-engineer the MVP.** Get a working vertical slice fast, then expand (see phased plan).

---

## 3. Recommended stack (confirm with me before changing)

| Layer | Choice | Why |
|---|---|---|
| **Data backbone** | **OpenBB Platform** (Python, `pip install openbb`, AGPLv3) | Wraps ~100 providers — including the free ones for every asset class I need — under one unified API. Ships a FastAPI REST server and an MCP server out of the box. Saves weeks of per-provider integration. |
| **Backend** | **FastAPI** (Python 3.11+) | Hosts OpenBB's REST API plus our own endpoints for aggregation, caching, screening, alerts, and backtests. |
| **Real-time** | **FastAPI WebSockets** fanning out exchange feeds | Crypto from exchange WebSockets (free, true real-time); equities from Alpaca IEX / Finnhub WebSockets (free tiers). |
| **Storage/cache** | **DuckDB** (historical bars/analytics) + **SQLite** (app state: watchlists, layouts, alerts) + **Parquet** for bulk history | Embedded, zero-config, fast for time-series. |
| **Frontend** | **React + TypeScript + Vite**, **TradingView Lightweight Charts** (free, Canvas/WebGL, ~45KB), **react-grid-layout** for draggable/resizable panels, **TanStack Query** for data, **Zustand** for state | Lightweight Charts is the best purpose-built free financial charting lib. Grid layout gives the multi-panel terminal feel. |
| **Desktop shell** | **Tauri** (Rust) wrapping the React app, launching the Python backend as a **sidecar** process | Smaller/faster than Electron, "sleek" native feel. *Fallback: Electron if Rust toolchain is a problem on my OS.* |
| **AI copilot (stretch)** | OpenBB **MCP server** wired to an AI agent | Lets me ask natural-language research questions inside the terminal. |
| **Styling** | Tailwind CSS + a dark "trading desk" theme (near-black bg, mono numerics, green/red deltas) | Fast, consistent, terminal aesthetic. |

**I already have Alpaca API keys.** Treat Alpaca as a configured, first-class provider from Phase 1 — not an optional add-on. This unlocks, for free:
- **Real-time IEX equity streaming** (bars/quotes over WebSocket) — make this the primary live equities source (still badge it `IEX-only (~2-5% vol)`).
- **Crypto data** — a second free crypto feed alongside the exchange WebSockets.
- **Paper trading account** — the portfolio panel should sync real Alpaca paper positions/orders/P&L via the trading API, not just manual entry.
- Hooks for **live execution later** if I choose to enable it.

Note: full **options** data still needs Alpaca's paid tier, so keep options on the free delayed sources (yfinance/CBOE/Tradier sandbox) per §4.

My **paper-trading keys are already in a local `.env`** (`ALPACA_API_KEY`, `ALPACA_SECRET_KEY`, `ALPACA_PAPER=true`, base URL `https://paper-api.alpaca.markets`). Wire both OpenBB's Alpaca provider and the Alpaca SDK to read credentials from `.env` only — never hardcode them, never commit them, and make sure `.env` is in `.gitignore`. Default all trading to the paper endpoint.

If you believe a different choice is materially better (e.g., a TUI instead of desktop, or Electron over Tauri for my OS), say so and explain the tradeoff **before** building — don't silently substitute.

---

## 4. Free data source map (the heart of the project)

Configure OpenBB providers first; only hand-roll an integration when OpenBB lacks a free source for that class. For each panel, wire a **primary** free source and a **fallback**, and surface the freshness badge.

### US Stocks & ETFs
- **yfinance** (Yahoo) — free, broad, EOD + delayed intraday, fundamentals, dividends, splits. Rate-limit-friendly only at low volume. → label `EOD` / `~15m DELAYED`.
- **Alpaca** (keys in hand) — **primary real-time source**: IEX real-time bars/quotes + WebSocket streaming. → label `IEX-only (~2-5% vol)`.
- **Finnhub** free tier — real-time quotes + WebSocket streaming, rate-limited.
- **Stooq** — free EOD CSV (good historical fallback).
- **SEC EDGAR** (via OpenBB `sec`) — fundamentals from XBRL, free and authoritative.

### Options
> Free options data is the weakest area — be explicit about this in the UI.
- **yfinance** option chains — free, delayed.
- **CBOE** (OpenBB `cboe`) — delayed chains/quotes.
- **Tradier sandbox** — free, delayed, **unlimited option chains** (good for full-chain views). → all label `~15m DELAYED`.
- Compute greeks locally (Black–Scholes / binomial) since free greeks are spotty.

### Crypto (strongest free real-time)
- **Binance / Coinbase / Kraken** public REST + **WebSocket** — free, true real-time trades/orderbook/bars. → label `LIVE`.
- **CoinGecko** free tier — market caps, broad coin metadata, historical.
- **Deribit** (OpenBB `deribit`) — crypto derivatives/options.

### Forex
> Free real-time FX is limited; expect delayed/EOD.
- **yfinance** FX pairs, **Twelve Data** free tier, **Alpha Vantage** FX (low daily limits).
- **ECB** (OpenBB `ecb`) reference rates, **FRED** for major exchange rates. → label `EOD` / `~delayed`.

### Fixed income / bonds
> Free coverage is strong for govvies/rates, thin for corporates.
- **FRED** — Treasury yields, the full **yield curve**, SOFR, fed funds, spreads. Free and excellent. → build a live-updating yield-curve panel.
- **US Treasury FiscalData API** — auctions, rates, debt.
- OpenBB `fixedincome` / `government` endpoints. Flag corporate-bond data as "limited on free tier."

### Macro + News + Filings
- **Macro:** FRED, BLS, IMF, World Bank, OECD, ECB — all free via OpenBB. Build a macro dashboard (CPI, unemployment, GDP, PMIs, rates).
- **News:** Finnhub news (free), Tiingo news, Biztoc (OpenBB `biztoc`), plus RSS feeds (SEC, CNBC, Reuters, MarketWatch). De-dupe and tag by ticker.
- **Filings:** SEC EDGAR (OpenBB `sec`) — full-text search, 10-K/10-Q/8-K, insider (Form 4) tracking.

Maintain a `DATA_SOURCES.md` that lists, per asset class: provider, what's free, the freshness, the rate limit, and how to get the key.

---

## 5. Architecture

```
┌────────────────────────────────────────────────────────────────┐
│  Tauri desktop shell (Rust)                                      │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  React + TS frontend (Vite)                              │   │
│  │   • react-grid-layout panels  • Lightweight Charts       │   │
│  │   • command palette (Bloomberg-style)  • dark theme      │   │
│  └──────────────┬───────────────────────────┬───────────────┘   │
│                 │ REST (TanStack Query)      │ WebSocket          │
└─────────────────┼───────────────────────────┼────────────────────┘
                  │                            │
        ┌─────────▼────────────────────────────▼─────────┐
        │  Python backend (FastAPI)  ── launched as       │
        │  Tauri sidecar process                          │
        │   • OpenBB Platform (unified data API)          │
        │   • /api/* aggregation, screener, backtest      │
        │   • /ws live fan-out (crypto WS, equities WS)   │
        │   • alerts engine, scheduler                    │
        │   • OpenBB MCP server (optional AI copilot)     │
        └───────┬───────────────────────┬─────────────────┘
                │                        │
        ┌───────▼──────┐        ┌────────▼─────────┐
        │ DuckDB +     │        │ Free providers   │
        │ SQLite +     │        │ (yfinance, FRED, │
        │ Parquet cache│        │ Alpaca, Finnhub, │
        └──────────────┘        │ CBOE, exchanges) │
                                └──────────────────┘
```

Key behaviors:
- **Caching layer** in front of every provider call (respect free-tier rate limits; serve from DuckDB when fresh enough).
- **Graceful degradation**: if a provider is rate-limited/down, fall back and downgrade the freshness badge rather than erroring out.
- **Sidecar lifecycle**: Tauri starts/stops the Python backend; show a splash/health-check until the backend is ready.

---

## 6. Feature modules ("full capability")

Build these as independent, lazy-loaded panels the user can add/remove/arrange on a grid. Persist layouts.

1. **Command palette** — Bloomberg-style: type a ticker + function (e.g. `AAPL DES`, `BTC GP`, `US10Y`, `CPI`). Fuzzy search across tickers, functions, and saved views. Keyboard-first.
2. **Watchlists** — multiple, reorderable, live-updating quotes with sparklines and % change heat coloring.
3. **Advanced chart** — Lightweight Charts: candlesticks, multiple timeframes, volume, overlays (MAs, VWAP, Bollinger), drawing tools, indicators (RSI, MACD, etc.). Compare mode.
4. **Quote/overview ("DES")** — company/asset description, key stats, fundamentals snapshot, next earnings, dividend info.
5. **Fundamentals** — income statement, balance sheet, cash flow (from SEC/yfinance), ratios, peer comparison.
6. **Equity screener** — filter the universe by market cap, valuation, momentum, sector, etc.
7. **Options panel** — full option chain, greeks (computed locally), implied vol surface, max-pain. Clearly delayed-labeled.
8. **Crypto panel** — live orderbook depth, trades tape, funding rates, multi-exchange price, dominance.
9. **Forex panel** — major/minor pairs grid, cross rates, rate differentials.
10. **Fixed income** — interactive **US Treasury yield curve**, historical curve animation, key rates/spreads from FRED.
11. **Macro dashboard** — CPI, unemployment, GDP, PMI, rates; charts + release calendar (FRED/BLS).
12. **News feed** — aggregated, de-duped, ticker-tagged, filterable; click-through to source.
13. **Filings explorer** — SEC EDGAR search, 10-K/10-Q/8-K viewer, insider (Form 4) tracker.
14. **Economic calendar** — upcoming macro releases + earnings dates.
15. **Alerts engine** — price/indicator/news alerts with desktop notifications.
16. **Portfolio tracker** — syncs my **Alpaca paper account** (positions, orders, P&L) via the trading API, plus optional manual positions; allocation, basic risk (beta, drawdown).
17. **Backtester (stretch)** — simple strategy backtests on cached historical bars; equity curve + stats.
18. **AI copilot (stretch)** — natural-language research via OpenBB MCP ("show me AAPL's last 4 quarters of FCF and chart it").

Each module should declare its data dependencies and required keys so the app can gray out panels whose keys aren't configured.

---

## 7. Suggested repository structure

```
openterminal/
├─ backend/
│  ├─ app/
│  │  ├─ main.py            # FastAPI entrypoint
│  │  ├─ routers/           # equities, options, crypto, fx, fixedincome, macro, news, filings
│  │  ├─ providers/         # thin wrappers + fallbacks over OpenBB / direct APIs
│  │  ├─ realtime/          # WebSocket fan-out (crypto, equities)
│  │  ├─ cache/             # DuckDB/SQLite/Parquet layer + rate-limit guards
│  │  ├─ alerts/            # alerts engine + scheduler
│  │  └─ models/            # pydantic schemas
│  ├─ pyproject.toml
│  └─ .env.example          # every free key documented
├─ frontend/
│  ├─ src/
│  │  ├─ panels/            # one folder per module in §6
│  │  ├─ components/        # chart, datagrid, command-palette, freshness-badge
│  │  ├─ lib/               # api client, ws client, formatting
│  │  ├─ store/             # zustand stores (layout, watchlists, settings)
│  │  └─ theme/             # tailwind dark trading theme
│  ├─ index.html
│  └─ vite.config.ts
├─ src-tauri/               # Tauri shell + sidecar config
├─ DATA_SOURCES.md          # per-asset free-source map, limits, key instructions
├─ README.md                # setup, run, package instructions
└─ .gitignore
```

---

## 8. Phased build plan

Work in vertical slices. After each phase, run it, show me, and get sign-off before the next.

- **Phase 0 — Scaffold.** Repo, backend skeleton, frontend skeleton, Tauri shell launching the Python sidecar, health check, dark theme shell with an empty draggable grid and the command palette stub. *Deliverable: empty terminal window that boots cleanly.*
- **Phase 1 — Equities vertical slice.** Watchlist + live/EOD quotes + advanced chart + overview panel for US stocks/ETFs, with caching and freshness badges. *This proves the whole pipeline end-to-end.*
- **Phase 2 — Crypto (real-time).** Exchange WebSocket streaming, live chart, orderbook/trades tape. Proves the real-time layer.
- **Phase 3 — Macro + News + Filings.** FRED macro dashboard, news feed, SEC EDGAR explorer.
- **Phase 4 — Fixed income + Forex.** Yield curve, rates, FX grid.
- **Phase 5 — Options.** Full chain, locally-computed greeks, IV.
- **Phase 6 — Fundamentals + Screener + Portfolio + Alerts.**
- **Phase 7 — Stretch.** Backtester, AI copilot (MCP), Alpaca paper-trading sync.
- **Phase 8 — Package.** Build a signed/installable desktop app for my OS; write run + update docs.

---

## 9. Quality bar & coding standards

- TypeScript strict mode; Python type hints + pydantic everywhere; lint/format (ruff + eslint/prettier).
- Every external call wrapped with timeout, retry/backoff, and rate-limit awareness.
- No secrets in code or git. `.env` only; `.env.example` documents every key with a link to obtain it.
- Loading/empty/error states for every panel; never a blank crash.
- Numbers formatted like a trading terminal (monospace, thousands separators, fixed decimals, colored deltas).
- Reasonable tests on the cache layer, providers, and the alerts engine.
- Keep modules decoupled so I can add a new asset class without touching the core.
- Commit in logical chunks with clear messages.

---

## 10. Known free-tier limitations to design around (surface these, don't hide them)

- Equities "real-time" on free tiers = **IEX-only (~2-5% of volume)** or **~15-min delayed**. Full SIP tape is paywalled.
- **Options & forex** free data is mostly **delayed**; treat greeks/IV as approximate (compute locally).
- Free providers have **strict rate limits** (e.g., Alpha Vantage ~25 calls/day). The cache layer must minimize calls and degrade gracefully.
- `yfinance` is an unofficial Yahoo scraper — can break; always have a fallback (Stooq/Alpaca/Finnhub).
- Corporate-bond data is largely unavailable for free; fixed income will be strongest for **Treasuries/rates** (FRED).

---

## 11. Kickoff questions for me (ask before writing code)

1. **OS** — am I on macOS, Windows, or Linux? (Determines Tauri vs Electron and packaging.)
2. **Coding comfort** — should you explain setup steps in detail and run them for me, or just build and summarize?
3. **Tauri vs Electron** — fine to use Tauri (needs Rust toolchain), or prefer Electron (Node only)?
4. **AI copilot** — wire up the OpenBB MCP copilot now (Phase 7), or skip for v1?
5. **Live trading** — start with my **Alpaca paper account** (safe, no real money) and leave hooks for switching to live execution later — or do you want real-money trading wired in now? (Default: paper only.)
6. **Any must-have panel** from §6 you want prioritized into the Phase 1 slice?

When I've answered, propose: the confirmed stack, the exact Phase 0/1 task list, and the list of free API keys I need to register for — then start scaffolding.
