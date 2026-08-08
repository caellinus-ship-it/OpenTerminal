# ◈ OpenTerminal

A self-hosted, **$0/month** Bloomberg-style multi-asset financial terminal that runs entirely on your machine using only free data sources. Dark, multi-panel, keyboard-first.

> Built from `bloomberg-terminal-claude-code-prompt.md`. Stack adapted to this machine: **Electron** desktop shell (no Rust toolchain present) and **direct free providers** instead of the OpenBB Platform (reliable on Python 3.14). Same free-source coverage; OpenBB can be slotted behind the same provider interface later.

## What works today

Add any panel from the **+ Panel** menu. All panels are draggable / resizable (react-grid-layout) and the layout persists.

| Panel | What it does | Source | Freshness |
|---|---|---|---|
| **Watchlist** | live quotes, % heat coloring | Alpaca IEX → yfinance | `IEX ~2-5%` |
| **Chart** | candles + volume, SMA/EMA/Bollinger/RSI overlays, 5m→1wk | yfinance | `EOD` / `~15m` |
| **Crypto Chart** | candlesticks + indicators, 1m→1d | Coinbase | `LIVE` |
| **Overview (DES)** | profile, fundamentals snapshot | yfinance | `EOD` |
| **Fundamentals** | income / balance / cash-flow, 5y | yfinance | `EOD` |
| **★ Predictor** | multi-signal directional score + Monte Carlo price projection | OpenTerminal | model |
| **Screener** | filter a universe by sector / P/E / div / momentum | yfinance | cached |
| **Backtester** | SMA-crossover equity curve vs buy-&-hold, stats | yfinance | `EOD` |
| **Options + Greeks** | full chain, **locally-computed** Δ Γ Θ V ρ, IV | yfinance + BS | `~15m` |
| **Crypto** | live tape + order book, multi-coin | Coinbase WS/REST | `LIVE` |
| **Forex** | majors + crosses grid | yfinance | `~15m` |
| **Yield Curve** | US Treasury constant maturities | FRED* | `EOD` |
| **Macro Dashboard** | CPI / unemployment / GDP / Fed funds, sparklines | FRED* | `EOD` |
| **News** | aggregated, de-duped, ticker-tagged | CNBC/MW/Yahoo/SEC RSS | live-ish |
| **Earnings Calendar** | upcoming earnings for watchlist | yfinance | `EOD` |
| **SEC Filings** | EDGAR 10-K/10-Q/8-K/Form-4 explorer | SEC EDGAR | `LIVE` |
| **Alerts** | price alerts + **desktop notifications** when crossed | — | `LIVE` |
| **Portfolio** | Alpaca **paper** account, positions, P&L | Alpaca | `LIVE` |
| **Trade · Paper** | submit/cancel **paper** orders | Alpaca | `LIVE` |
| **Command palette** | `⌘K`, Bloomberg-style `AAPL DES` / `BTC GP` | — | — |

\* Macro / yield curve need a free `FRED_API_KEY` (the panel shows how to add it).

> **Disclaimer:** the Predictor and Backtester are transparent statistical tools for research, **not investment advice**. All trading defaults to the Alpaca **paper** endpoint.

## Architecture

```
Electron shell (Node)
  └─ React + TS + Vite frontend  ──REST/WS──┐
                                            ▼
  └─ spawns Python FastAPI backend (sidecar, :8717)
        ├─ providers/  equities · crypto · macro · news · portfolio
        ├─ realtime/   Coinbase WS → /ws/crypto fan-out
        └─ cache/      DuckDB history + TTL memory cache + rate guards
```

Keys live **only** in `.env`, read by the Python process — never bundled, never sent to the renderer.

## Setup

```bash
# 1. Backend (already done if you followed the build)
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt

# 2. Frontend
cd ../frontend && npm install

# 3. Electron orchestration
cd .. && npm install

# 4. Secrets — copy the template and fill in
cp backend/.env.example .env     # your Alpaca paper keys are already here
```

## Run

```bash
# Backend only (API at http://127.0.0.1:8717, docs at /docs)
npm run backend

# Frontend only (browser at http://127.0.0.1:5273)
npm run frontend

# Full desktop app (Vite + Electron + backend sidecar)
npm run dev
```

Open the app, press **⌘K**, type `NVDA DES` or `BTC GP`. Click a watchlist row to focus the chart/overview.

## Package a desktop app

```bash
npm run build:app     # -> dist/ .dmg (macOS)
```

## Data sources & limits
See [`DATA_SOURCES.md`](./DATA_SOURCES.md). Everything is free; freshness is labeled honestly on every panel.

## Roadmap (remaining)
- AI copilot (natural-language research over the data)
- Multi-watchlist management + portfolio risk analytics (beta, VaR)
- Options strategy builder + payoff diagrams; IV surface
- More predictor signals (news sentiment, sector relative strength) + walk-forward validation
- Signed/installable desktop build (`npm run build:app`)

New asset classes or tools drop in as a `providers/*.py` + a `panels/*.tsx` + one router, without touching the core.
