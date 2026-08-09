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
| **★ Factor Ranker** | cross-sectional factor model (linear + GBT), walk-forward IC/decile-spread/Deflated-Sharpe, risk-managed + diversified-sleeve backtests, and a **paper-only autotrader** rebalancer | OpenTerminal | model |
| **★ Model Prediction** | one stock's rank/percentile/expected-edge call from the Factor Ranker's model, plus its factor profile | OpenTerminal | model |
| **Predictor Reality Check** | walk-forward audit of the Predictor's own past calls — honest accuracy by conviction tier, which signals helped vs misled | OpenTerminal | model |
| **IV Surface** | implied vol across strikes × expiries, ATM term structure, 90/110 skew | yfinance + local BS | `~15m` |
| **★ Copilot** | natural-language Q&A grounded in this terminal's live data | Anthropic† | — |
| **Command palette** | `⌘K`, Bloomberg-style `AAPL DES` / `BTC GP` | — | — |

\* Macro / yield curve need a free `FRED_API_KEY` (the panel shows how to add it).

† **The Copilot is the one panel that isn't free.** It needs `ANTHROPIC_API_KEY` in
`.env` (get one at console.anthropic.com) and bills per request — everything else in
this terminal stays $0/month. The panel greys out with setup instructions until the
key is set. The key is read only by the Python backend and never reaches the
renderer, same as the Alpaca keys.

The copilot answers **only** from live tool calls against this terminal's own
providers — quotes, overview/key stats, statements, price history, the factor
model, news sentiment, and your paper portfolio — and each reply lists which of
those it used. It is prompted to pass through the model's own caveats (IEX-only
coverage, delayed options, the factor model's failed significance gate) rather
than quoting flattering headline numbers, and it has **no order-placing tool** by
design: trading stays behind the Trade panel and the autotrader's confirm step.

> **Disclaimer:** the Predictor, Factor Ranker, Model Prediction, and Backtester are transparent statistical tools for research, **not investment advice**. All trading — including the autotrader — defaults to the Alpaca **paper** endpoint and requires an explicit confirmation before it sends an order.

## Quant research engine

Beyond the single-asset Predictor, `backend/app/providers/{universe,xsection,model,portfolio_engine,sleeves,validation,ranker,audit}.py` implement a cross-sectional equity research pipeline over a ~360-name liquid US universe:

- **`xsection.py`** — point-in-time factor panel (momentum, vol, liquidity, reversal…) and walk-forward evaluation (Rank IC, decile spread, long-short Sharpe).
- **`model.py`** — a walk-forward, purged+embargoed gradient-boosted-tree model (`HistGradientBoostingRegressor`) as an alternative to the linear factor composite.
- **`portfolio_engine.py`** — turns the ranking signal into a risk-managed book: inverse-vol weighting, SPY-200dma trend overlay, vol targeting, partial beta hedge, dual-momentum defensive sleeve for idle cash.
- **`sleeves.py`** — blends four low-correlation return streams (long equity, market-neutral long-short, defensive, cross-asset trend) into one diversified book.
- **`validation.py`** — Deflated Sharpe Ratio / probability-of-backtest-overfitting checks, so every backtest reports whether its edge survives multiple-testing adjustment instead of just showing the flattering number.
- **`audit.py`** — iterates the Predictor against its own walk-forward history: which signals helped vs misled, and the honest accuracy at each conviction tier.
- **`autotrader.py`** — a **paper-only** rebalancer that holds the model's top-N picks with a 3% portfolio drawdown stop. `rebalance(dry_run=True)` (the default) only plans; sending real paper orders requires `dry_run=false` **and** an explicit confirm in the Factor Ranker panel's "Execute" button, which stays disabled until a fresh plan exists.

Every backtest/ranking response carries an honest disclaimer field (edge size, Deflated Sharpe significance, survivorship-bias caveat) — surface it in the UI rather than trusting the headline Sharpe alone.

`backend/research/*.py` are standalone dev scripts (`run_model.py`, `run_portfolio.py`, `run_sleeves.py`, `run_audit.py`, `run_xs.py`, `run_improve.py`, `plot_portfolio.py`, `agree.py`) used to develop/tune the above — not imported by the running app, run them directly with the backend venv for offline research.

## Architecture

```
Electron shell (Node)
  └─ React + TS + Vite frontend  ──REST/WS──┐
                                            ▼
  └─ spawns Python FastAPI backend (sidecar, :8717)
        ├─ providers/  equities · crypto · macro · news · portfolio · quant research engine (see above)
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

## What to build next
See [`ROADMAP.md`](./ROADMAP.md) — twelve proposed panels ranked by value ÷ effort,
every one built on data this terminal already pulls. Each is labelled a *signal*, a
*positioning read*, or *workflow*, so a good-looking panel can't launder a weak edge.

## Roadmap (remaining)
- AI copilot (natural-language research over the data)
- Multi-watchlist management + portfolio risk analytics (beta, VaR)
- Options strategy builder + payoff diagrams; IV surface
- More predictor signals (news sentiment, sector relative strength) + walk-forward validation
- Signed/installable desktop build (`npm run build:app`)

New asset classes or tools drop in as a `providers/*.py` + a `panels/*.tsx` + one router, without touching the core.
