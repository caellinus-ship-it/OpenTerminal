# Data Sources

Per-asset map of the **free** providers OpenTerminal uses, what's free, freshness, rate limits, and how to get the key. Every panel surfaces a freshness badge: `LIVE`, `IEX ~2-5%`, `~15m DELAYED`, or `EOD`.

| Asset class | Provider | Key needed? | What's free | Freshness | Rate limit / notes |
|---|---|---|---|---|---|
| US Equities (live) | **Alpaca** (IEX feed) | Yes — in hand | Real-time IEX trades/quotes/snapshot, WS streaming | `IEX ~2-5% vol` | Free tier = IEX only (~2-5% of consolidated volume), not full SIP |
| US Equities (history/fundamentals) | **yfinance** (Yahoo) | No | EOD + delayed intraday bars, fundamentals, profile | `EOD` / `~15m DELAYED` | Unofficial scraper — keep low volume; can break, fall back to Alpaca/Stooq |
| Equities (fallback EOD) | Stooq | No | EOD CSV history | `EOD` | Good historical backstop (not yet wired) |
| Crypto (live) | **Coinbase Exchange** public API | No | Real-time ticker, candles, order book, WS feed | `LIVE` | True real-time, generous public limits |
| Crypto (metadata) | CoinGecko | No (free tier) | Market caps, coin metadata | `~delayed` | ~10-30 calls/min (not yet wired) |
| Macro + Rates | **FRED** (St. Louis Fed) | Yes (free) | CPI, unemployment, GDP, Fed funds, full Treasury curve | `EOD` | Free key, very generous. Get it: https://fred.stlouisfed.org/docs/api/api_key.html |
| News | CNBC / MarketWatch / Yahoo / SEC RSS | No | Headlines, links, light ticker tagging | `LIVE-ish` | Public RSS; de-duped in-app |
| Portfolio | **Alpaca** paper account (read-only) | Yes — in hand | Account equity, positions, P&L | `LIVE` | GET only — OpenTerminal cannot place, cancel, or close anything |

## Quant research engine
The cross-sectional Factor Ranker / Model Prediction / Predictor Reality Check panels (see README's "Quant research engine" section) run entirely on data already listed above — a ~360-name `yf.download` bulk panel (equities, EOD) cached to disk once/day, plus the same defensive/trend ETF sets. No additional keys or providers; the model/backtest computation itself (scikit-learn, scipy) is local, not a data source.

## Keys you have
- **Alpaca paper** (`ALPACA_API_KEY` / `ALPACA_SECRET_KEY`) — wired as the primary live equities source **and** the portfolio panel.

## Keys worth adding (all free)
- **FRED_API_KEY** — unlocks the Macro dashboard and the US yield-curve panel. Highest value add.
- **FINNHUB_API_KEY** — get one at https://finnhub.io (60 req/min free). **Wired** as a quote fallback.
- **TIINGO_API_KEY** — get one at https://www.tiingo.com (~1000 req/day free). **Wired** as a quote fallback.

### Equity quote fallback chain
`get_quote` tries these in order and takes the first that returns a real price:

1. **Alpaca** IEX snapshot — real-time, `IEX-only (~2-5% vol)`
2. **yfinance** — `~15m DELAYED`
3. **Finnhub** → 4. **Tiingo** — only when their keys are set (`backend/app/providers/fallbacks.py`)

Steps 3-4 exist because yfinance is an unofficial scraper and the documented weak
link — before they were wired the chain simply ended at step 2, so a Yahoo outage
left the panel showing a blank price. Both are **inert without a key**: they return
`None` immediately, so the chain behaves exactly as before if you haven't added one.
Add a key to `.env` and restart the backend. `/api/system/status` reports which
providers are active, and every quote carries the `source` that actually served it.

## Known free-tier limits (surfaced, not hidden)
- Equities "real-time" on free tiers = **IEX only (~2-5% of volume)** or **~15-min delayed**. Full SIP tape is paywalled.
- **Options & forex** free data is mostly delayed; greeks/IV must be computed locally (planned).
- `yfinance` is an unofficial Yahoo scraper — always keep a fallback.
- Corporate-bond data is largely unavailable free; fixed income is strongest for **Treasuries/rates** (FRED).
