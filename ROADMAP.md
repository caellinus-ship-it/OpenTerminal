# Panel Roadmap — more trading value from the data we already pull

Every panel below is ranked by **value ÷ effort**, and the filter for inclusion was
deliberately strict: *does this extract signal from data this terminal already
fetches?* Nothing here needs a paid feed. Where a proposal needs one extra free
symbol or endpoint, it says so.

The honesty rule the rest of this codebase follows applies here too. Each entry
states plainly whether it is a **signal** (published evidence it predicts
returns), a **positioning read** (tells you where risk sits, not which way it
goes), or **workflow** (saves you time, predicts nothing). Do not let a pretty
panel launder a weak edge.

---

## Tier 1 — build these first

**Status: all four shipped.** Panels `★ Gamma Exposure`, `★ Book vs Model`,
`★ Earnings Move`, `★ Vol Regime`. Two carry guards worth knowing about: Vol
Regime flags when yfinance's `^VIX3M` feed lags spot VIX (it routinely does, by
weeks), and Earnings Move withholds its rich/cheap verdict when the nearest
expiry sits too far past the announcement for the straddle to be about the
event at all.

### 1. Gamma Exposure (GEX) — *positioning read*
**What:** Aggregate dealer gamma by strike — `Σ (OI × gamma × 100 × spot²)`, calls
positive / puts negative — plotted against spot with the **zero-gamma flip point**
marked.

**Why it helps:** Above the flip, dealers are long gamma and hedge *against* moves
(mean-reverting, vol suppressed); below it they hedge *with* moves (trend
amplifying, vol expands). It tells you which volatility regime you're trading
inside — a different question from direction. Large strikes act as pins into
expiry.

**Data:** 100% in hand. `options.get_chain` already returns per-strike open
interest and `options._greeks` already computes gamma locally. This is arithmetic
over data we fetch today.

**Effort:** Low — one provider function plus a chart panel.

**Honesty:** GEX is a real dealer-hedging mechanic, but evidence for it as a
*directional* signal is thin, and retail versions make strong assumptions about
dealer sign conventions. Label it a positioning read, show the assumption, never
phrase it as buy/sell.

---

### 2. Portfolio vs Model diff — *workflow, highest leverage*
**What:** Your live Alpaca paper book joined against the factor model's current
ranking. Three columns that matter: positions the model would **not** hold
(bottom-quintile names you own), model longs you're **missing**, and per-position
percentile drift since entry.

**Why it helps:** The most actionable panel on the list. It turns the model from
something you *read* into something that audits your book, and it shows you the
gap between the two *before* you decide to act on it in your broker.

**Data:** 100% in hand — `portfolio.get_positions` + `ranker.model_ranking`.

**Effort:** Low. A join, no new math.

---

### 3. Earnings implied move vs. actual — *signal (well documented)*
**What:** For each upcoming earnings date in your watchlist: the options-implied
move (ATM straddle ÷ spot, front expiry) next to the distribution of that stock's
**actual** post-earnings moves over the last 8–12 quarters.

**Why it helps:** The gap between implied and realised post-earnings moves is one
of the better-documented edges available to retail, and it's directly tradeable —
sell premium where implied consistently overshoots, buy where it undershoots. It
also flags which holdings carry event risk this week.

**Data:** In hand — `options.get_chain` (straddle), `calendar` (earnings dates),
`equities.get_bars` (realised moves).

**Effort:** Medium — needs a routine aligning historical earnings dates to
next-day returns.

---

### 4. Volatility regime (VIX term structure) — *signal-adjacent, cheap*
**What:** `^VIX` vs `^VIX3M` ratio with history. Contango (< 1) = calm;
backwardation (> 1) = stress. Overlay SPY drawdowns.

**Why it helps:** Term-structure inversion is among the cleaner risk-off signals,
and it pairs naturally with the risk-managed book's existing trend overlay — it
gives you a *reason* the vol-target engine is de-risking.

**Data:** One line of new work — `^VIX` and `^VIX3M` are free via yfinance, which
we already use.

**Effort:** Low.

---

## Tier 2 — strong, more work

### 5. Factor regime dashboard — *diagnostic*
**What:** Rolling 60/120-day rank-IC **per factor** (momentum, residual momentum,
low-vol, liquidity, reversal), so you can see which factors are paying now and
which have broken down.

**Why it helps:** The Ranker tells you *what* it likes; this tells you *whether its
reasoning currently works*. A momentum book in a momentum-crash regime is the most
expensive failure mode in this system, and the terminal gives you no early warning
of it today.

**Data:** In hand — `xsection.feature_panel` plus the daily IC series
`composite_scores` already computes internally and then discards. Mostly surfacing
what's being thrown away.

**Effort:** Medium.

---

### 6. Insider cluster buying — *signal (documented)*
**What:** Form-4 open-market **buys** clustered by company — 3+ distinct insiders
buying within 30 days, weighted by size relative to their holdings.

**Why it helps:** Isolated insider buys are noise; *cluster* buys by multiple
officers are among the more robust documented anomalies. Filtering for open-market
purchases (not option exercises or grants) is what separates signal from noise —
exactly what the current Insiders panel doesn't do.

**Data:** In hand — `insiders.py` already pulls Form 4.

**Effort:** Medium; the transaction-code filtering is the real work.

---

### 7. Unusual options activity — *weak signal, high engagement*
**What:** Scan watchlist chains for volume ≫ open interest (fresh positioning),
outsized single strikes, and IV spikes vs the 20-day average.

**Why it helps:** Surfaces where new money is positioning before it shows in price.

**Effort:** Medium.

**Honesty:** The weakest "signal" here and the most likely to be noise — retail UOA
feeds are notorious for it. Most flow is hedging, not speculation, and you can't
see the other leg. Build it as a scanner that *raises questions*, never as an
alert implying conviction.

---

### 8. Sector rotation (RRG-style) — *positioning read*
**What:** The 11 sector ETFs on relative-strength vs relative-momentum axes,
showing the leading → weakening → lagging → improving cycle, with a multi-week
tail.

**Why it helps:** Makes the model's sector-neutralisation legible — you can see
*what* exposure is being stripped and whether that was right this quarter.

**Data:** In hand — `sectors.py` already has the ETF set.

**Effort:** Medium (mostly visualization).

---

## Tier 3 — worthwhile, lower urgency

**9. Crypto basis & carry** — perp funding (already fetched from OKX) vs spot,
annualised: the cash-and-carry return, plus a crowding gauge when funding goes
extreme. Funding is on screen today but never contextualised as carry.

**10. Pre-trade position sizer** — given a symbol and account equity, size the
position with the same inverse-vol + vol-target math `portfolio_engine` already
runs in backtests. Turns the risk engine into a pre-trade tool instead of a
post-hoc report. Low effort.

**11. Trade journal / post-trade attribution** — Alpaca order history joined to
entry-time model percentile and factor profile, to answer "am I making money where
the model said I would?" — the only honest way to tell whether *you* add or
destroy value versus the system.

**12. Yield-curve regime** — 2s10s / 3m10y inversion history with recession-lead
overlay. FRED already wired; presentation work only.

---

## Deliberately NOT recommended

- **Level 2 / full depth for equities** — the free Alpaca tier is IEX-only (~2-5%
  of volume). A depth panel on it would look authoritative while being
  structurally misleading about where liquidity actually is.
- **Social / Reddit sentiment** — free endpoints are unreliable and trivially
  gamed, and this project already learned how badly a naive lexicon scores
  financial text.
- **A performance number on any new signal** without walk-forward and
  Deflated-Sharpe treatment through `validation.py`. Every new signal clears the
  same significance gate the factor model does, or it ships without a headline
  number.

---

## Suggested order

**1 → 2 → 4** first: all low effort, all on data already in hand, and each answers
a question the terminal currently can't. Then **3**, the strongest genuine edge on
the list. Then **5**, which protects everything else by telling you when the
model's premise has stopped working.
