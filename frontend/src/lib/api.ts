// Backend base URL. In dev/Electron the Python sidecar listens on 8717.
export const API_BASE =
  (window as any).__OPENTERMINAL_API__ || "http://127.0.0.1:8717";

async function get<T>(path: string): Promise<T> {
  const r = await fetch(`${API_BASE}${path}`);
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
  return r.json() as Promise<T>;
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error((data as any)?.detail || `${r.status} ${r.statusText}`);
  return data as T;
}

async function del<T = unknown>(path: string): Promise<T> {
  const r = await fetch(`${API_BASE}${path}`, { method: "DELETE" });
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
  return r.json() as Promise<T>;
}

export type Freshness =
  | "LIVE" | "~15m DELAYED" | "EOD" | "IEX-only (~2-5% vol)" | "UNKNOWN";

export interface Quote {
  symbol: string; price: number | null; change: number | null;
  change_pct: number | null; prev_close: number | null; open: number | null;
  day_high: number | null; day_low: number | null; volume: number | null;
  bid: number | null; ask: number | null; currency: string;
  source: string; freshness: Freshness; asof: string | null;
}
export interface Bar { time: number; open: number; high: number; low: number; close: number; volume: number | null; }
export interface BarSet { symbol: string; interval: string; bars: Bar[]; source: string; freshness: Freshness; }
export interface Overview {
  symbol: string; name: string | null; asset_type: string | null;
  exchange: string | null; sector: string | null; industry: string | null;
  description: string | null; market_cap: number | null; pe_ratio: number | null;
  eps: number | null; dividend_yield: number | null; beta: number | null;
  week52_high: number | null; week52_low: number | null; avg_volume: number | null;
  website: string | null; source: string; freshness: Freshness;
}
export interface NewsItem { title: string; source: string; url: string; published: string | null; summary: string | null; tickers: string[]; category?: string; sentiment?: number | null; sentiment_hits?: number | null; }
export interface CopilotMsg { role: "user" | "assistant"; content: string; }
export interface CopilotReply {
  answer?: string; error?: string; refused?: boolean; truncated?: boolean;
  model?: string;
  trace?: { tool: string; input: Record<string, unknown>; error: boolean }[];
  usage?: { input: number; output: number };
}
export interface VolRegimePoint {
  date: string; ratio: number; vix: number; spx_drawdown_pct?: number;
}
export interface VolRegime {
  as_of: string; vix_as_of: string; stale_days: number; is_stale: boolean;
  vix: number; vix3m: number; ratio: number;
  regime: "contango" | "backwardation"; stressed: boolean;
  ratio_percentile: number; days_inverted_last_90: number;
  pct_of_window_inverted: number; window: string;
  series: VolRegimePoint[];
  source: string; freshness: Freshness; disclaimer: string; error?: string;
}
export interface EarningsMoveRow {
  date: string; timing: string; session_used: string;
  move_pct: number; abs_move_pct: number;
}
export interface EarningsImplied {
  expiration?: string; days_to_exp?: number; strike?: number; straddle?: number;
  implied_move_pct?: number; spot?: number; covers_earnings?: boolean;
  // Days between the announcement and the expiry. Large gaps mean the straddle
  // is mostly ordinary time value, so `reliable` goes false and the backend
  // withholds the verdict rather than publishing a misleading comparison.
  days_expiry_after_earnings?: number | null; reliable?: boolean; error?: string;
}
export interface EarningsMove {
  symbol: string; next_earnings: string | null; next_earnings_timing: string | null;
  implied: EarningsImplied; history: EarningsMoveRow[]; n_quarters: number;
  median_abs_move_pct: number; mean_abs_move_pct: number;
  max_abs_move_pct: number; min_abs_move_pct: number;
  up_quarters: number; down_quarters: number; unknown_timing_count: number;
  exceeded_implied_count?: number; exceeded_implied_pct?: number;
  implied_vs_median_pts?: number; premium_verdict?: string; implied_warning?: string;
  source: string; freshness: Freshness; disclaimer: string; error?: string;
}
export interface ModelDiffRow {
  symbol: string; market_value: number; unrealized_pl_pct: number;
  percentile: number; model_score: number; expected_edge_pct: number;
  bucket: string; verdict: string;
}
export interface ModelDiff {
  as_of: string; horizon: number; engine: string; model: string;
  universe_size: number; n_positions: number; n_rated: number; n_unrated: number;
  n_disliked: number; n_liked: number;
  pct_capital_model_likes: number; pct_capital_model_dislikes: number;
  held: ModelDiffRow[]; disliked: ModelDiffRow[];
  missing_longs: { symbol: string; percentile: number; expected_edge_pct: number }[];
  unrated: { symbol: string; market_value: number; unrealized_pl_pct: number }[];
  mean_rank_ic: number; dsr_significant: boolean;
  disclaimer: string; error?: string;
}
export interface GexStrike {
  strike: number; call_gex: number; put_gex: number; net_gex: number;
  call_oi: number; put_oi: number;
}
export interface GexData {
  symbol: string; spot: number; expiration: string | null; expirations: string[];
  days_to_exp: number; total_gex: number; regime: "positive" | "negative";
  flip_point: number | null; strikes: GexStrike[]; top_strikes: GexStrike[];
  source: string; freshness: Freshness; disclaimer: string; error?: string;
}
export interface IVSurfaceRow {
  expiration: string; days_to_exp: number; atm_iv: number;
  skew_pts: number | null; ivs: (number | null)[];
}
export interface IVSurface {
  symbol: string; spot: number | null;
  grid: { moneyness: number[]; rows: IVSurfaceRow[]; iv_min: number | null; iv_max: number | null };
  slices: { expiration: string; days_to_exp: number; atm_iv: number; skew_pts: number | null; n_points: number }[];
  filtered_out: number; filters: { min_open_interest: number; requires_nonzero_bid: boolean; iv_band_pct: number[] };
  source: string; freshness: string; disclaimer: string; error?: string;
}
export interface SentimentHeadline { title: string; source: string; url: string; sentiment: number; bucket: string; }
export interface SymbolSentiment {
  symbol: string; score: number | null; bucket: string; n_articles: number;
  bullish: number; bearish: number; neutral: number;
  headlines: SentimentHeadline[]; disclaimer: string;
}
export interface OrderBook {
  symbol: string; bids: number[][]; asks: number[][];
  best_bid: number | null; best_ask: number | null; spread: number | null;
  spread_pct: number | null; bid_depth: number; ask_depth: number; freshness: Freshness;
}
export interface StockBook {
  symbol: string; bid: number | null; bid_size: number | null;
  ask: number | null; ask_size: number | null; spread: number | null;
  spread_pct: number | null; freshness: Freshness; error?: string;
}
export interface BookRow {
  symbol: string; bid: number | null; bid_size: number | null; ask: number | null;
  ask_size: number | null; mid: number | null; spread: number | null; spread_pct: number | null;
}
export interface Position { symbol: string; qty: number; avg_entry: number; market_value: number | null; current_price: number | null; unrealized_pl: number | null; unrealized_pl_pct: number | null; }
export interface Account { paper: boolean; equity: number; cash: number; buying_power: number; portfolio_value: number; last_equity: number; currency: string; status: string; }
export interface CurvePoint { tenor: string; yield: number; }
export interface SystemStatus { providers: Record<string, boolean>; alpaca_paper: boolean; version: string; }
export interface StmtTable { periods: string[]; rows: { label: string; values: (number | null)[] }[]; }
export interface Statements { symbol: string; income: StmtTable; balance: StmtTable; cashflow: StmtTable; freshness: Freshness; }
export interface OptionRow {
  strike: number; last: number | null; bid: number | null; ask: number | null;
  volume: number | null; open_interest: number | null; iv: number | null;
  delta: number | null; gamma: number | null; theta: number | null;
  vega: number | null; rho: number | null; itm: boolean;
}
export interface OptionChain {
  symbol: string; expiration: string | null; expirations: string[];
  spot: number | null; days_to_exp: number; calls: OptionRow[]; puts: OptionRow[]; freshness: Freshness;
}
export interface Filing { form: string; date: string; url: string; }
export interface Filings { symbol: string; cik: string | null; name?: string; filings: Filing[]; }
export interface MacroSeries { series_id: string; title: string; points: { time: string; value: number }[]; source: string; freshness: Freshness; }
export interface Order { id: string; symbol: string; side: string; qty: string | null; notional?: string | null; type: string; status: string; filled_avg_price?: string | null; submitted_at?: string; limit_price?: string | null; }

export const api = {
  status: () => get<SystemStatus>("/api/system/status"),
  eqQuote: (s: string) => get<Quote>(`/api/equities/quote/${s}`),
  eqQuotes: (s: string[]) => get<Quote[]>(`/api/equities/quotes?symbols=${s.join(",")}`),
  eqBars: (s: string, i: string) => get<BarSet>(`/api/equities/bars/${s}?interval=${i}`),
  eqOverview: (s: string) => get<Overview>(`/api/equities/overview/${s}`),
  cxQuote: (s: string) => get<Quote>(`/api/crypto/quote/${s}`),
  cxBars: (s: string, i: string) => get<BarSet>(`/api/crypto/bars/${s}?interval=${i}`),
  cxOrderbook: (s: string) => get<OrderBook>(`/api/crypto/orderbook/${s}`),
  cxBookSummary: (symbols: string[]) => get<{ rows: BookRow[]; freshness: Freshness }>(`/api/crypto/book-summary?symbols=${symbols.join(",")}`),
  eqOrderbook: (s: string) => get<StockBook>(`/api/equities/orderbook/${s}`),
  eqBookSummary: (symbols: string[]) => get<{ rows: BookRow[]; freshness: Freshness }>(`/api/equities/book-summary?symbols=${symbols.join(",")}`),
  news: (limit = 120, category?: string) => get<NewsItem[]>(`/api/news?limit=${limit}${category && category !== "all" ? `&category=${category}` : ""}`),
  newsSentiment: (s: string) => get<SymbolSentiment>(`/api/news/sentiment/${s}`),
  ivSurface: (s: string) => get<IVSurface>(`/api/options/surface/${s}`),
  volRegime: (period = "2y") =>
    get<VolRegime>(`/api/macro/vol-regime?period=${period}`),
  modelDiff: (horizon = 42) =>
    get<ModelDiff>(`/api/portfolio/model-diff?horizon=${horizon}`),
  gex: (s: string, exp?: string) =>
    get<GexData>(`/api/options/gex/${s}${exp ? `?expiration=${exp}` : ""}`),
  copilotStatus: () => get<{ available: boolean; model: string }>("/api/copilot/status"),
  copilotChat: (messages: CopilotMsg[]) =>
    post<CopilotReply>("/api/copilot/chat", { messages }),
  yieldCurve: () => get<{ curve: CurvePoint[]; source: string; freshness: string }>("/api/macro/yield-curve"),
  macroDashboard: () => get<MacroSeries[]>("/api/macro/dashboard"),
  account: () => get<Account>("/api/portfolio/account"),
  positions: () => get<Position[]>("/api/portfolio/positions"),
  orders: (limit = 50) => get<Order[]>(`/api/portfolio/orders?limit=${limit}`),
  fundamentals: (s: string) => get<Statements>(`/api/fundamentals/${s}`),
  forexGrid: () => get<Quote[]>("/api/forex/grid"),
  optionChain: (s: string, exp?: string) => get<OptionChain>(`/api/options/chain/${s}${exp ? `?expiration=${exp}` : ""}`),
  filings: (s: string) => get<Filings>(`/api/filings/${s}`),
  placeOrder: (body: { symbol: string; side: string; qty?: number; notional?: number; type: string; limit_price?: number }) =>
    post<Order>("/api/portfolio/orders", body),
  cancelOrder: (id: string) => del(`/api/portfolio/orders/${id}`),
  closePosition: (symbol: string, percentage?: number) =>
    del(`/api/portfolio/positions/${symbol}${percentage != null ? `?percentage=${percentage}` : ""}`),
  closeAllPositions: () => del("/api/portfolio/positions"),
  alerts: () => get<Alert[]>("/api/alerts"),
  addAlert: (body: { symbol: string; op: string; threshold: number; asset: string; note?: string }) =>
    post<Alert>("/api/alerts", body),
  removeAlert: (id: number) => del(`/api/alerts/${id}`),
  predict: (s: string) => get<Prediction>(`/api/predictor/${s}`),
  audit: (s: string) => get<AuditSummary>(`/api/audit/${s}`),
  ranker: (horizon = 42, engine = "linear", neutralize = true) =>
    get<Ranking>(`/api/ranker?horizon=${horizon}&engine=${engine}&neutralize=${neutralize}`),
  rankerBacktest: (horizon = 42, stopPct = 3, engine = "linear", neutralize = true) =>
    get<RankerBacktest>(`/api/ranker/backtest?horizon=${horizon}&stop_pct=${stopPct}&engine=${engine}&neutralize=${neutralize}`),
  rankerRiskManaged: (horizon = 42, engine = "linear", neutralize = true) =>
    get<RiskManagedBacktest>(`/api/ranker/risk_managed?horizon=${horizon}&engine=${engine}&neutralize=${neutralize}`),
  rankerDiversified: (horizon = 42, neutralize = true) =>
    get<DiversifiedBacktest>(`/api/ranker/diversified?horizon=${horizon}&neutralize=${neutralize}`),
  predict2: (s: string, horizon = 42, engine = "linear", neutralize = true) =>
    get<SymbolPrediction>(`/api/predict2/${s}?horizon=${horizon}&engine=${engine}&neutralize=${neutralize}`),
  autotraderStatus: () => get<AutotraderStatus>("/api/autotrader/status"),
  autotraderRebalance: (horizon = 42, maxPositions = 10, dryRun = true) =>
    post<RebalanceResult>(
      `/api/autotrader/rebalance?horizon=${horizon}&max_positions=${maxPositions}&dry_run=${dryRun}`, {}),
  risk: () => get<RiskReport>("/api/risk"),
  sectorHeatmap: () => get<SectorHeatmap>("/api/sectors/heatmap"),
  correlation: (symbols: string[], lookback = 90) =>
    get<CorrelationMatrix>(`/api/correlation?symbols=${symbols.join(",")}&lookback=${lookback}`),
  compare: (symbols: string[], lookback = 180) =>
    get<Comparison>(`/api/compare?symbols=${symbols.join(",")}&lookback=${lookback}`),
  seasonality: (s: string) => get<Seasonality>(`/api/seasonality/${s}`),
  maxPain: (s: string, exp?: string) => get<MaxPain>(`/api/options/maxpain/${s}${exp ? `?expiration=${exp}` : ""}`),
  earningsMove: (s: string) => get<EarningsMove>(`/api/options/earnings-move/${s}`),
  dividends: (s: string) => get<Dividends>(`/api/dividends/${s}`),
  insiders: (s: string) => get<Insiders>(`/api/insiders/${s}`),
  fundingRates: () => get<FundingRates>("/api/funding/rates"),
  strategyPresets: () => get<{ key: string; name: string }[]>("/api/strategy/presets"),
  strategy: (s: string, preset: string, exp?: string) =>
    get<Strategy>(`/api/strategy/${s}?preset=${preset}${exp ? `&expiration=${exp}` : ""}`),
  strategyStrikes: (s: string, exp?: string) =>
    get<StrikeChain>(`/api/strategy/strikes/${s}${exp ? `?expiration=${exp}` : ""}`),
  strategyCustom: (symbol: string, legs: CustomLegInput[], expiration?: string) =>
    post<Strategy>("/api/strategy/custom", { symbol, legs, expiration }),
  analysts: (s: string) => get<Analysts>(`/api/analysts/${s}`),
  keyStats: (s: string) => get<KeyStats>(`/api/company/${s}/keystats`),
  holders: (s: string) => get<Holders>(`/api/company/${s}/holders`),
  companyEarnings: (s: string) => get<CompanyEarnings>(`/api/company/${s}/earnings`),
  movers: () => get<Movers>("/api/markets/movers"),
  marketOverview: () => get<MarketOverview>("/api/markets/overview"),
  search: (q: string, asset = "equity", limit = 12) =>
    get<SearchResult[]>(`/api/search?q=${encodeURIComponent(q)}&asset=${asset}&limit=${limit}`),
};

export interface SearchResult { symbol: string; name: string; exchange: string; asset?: string; }
export interface KeyStats {
  symbol: string; name: string | null; sector: string | null; industry: string | null;
  employees: number | null; website: string | null; summary: string | null;
  valuation: Record<string, number | null>;
  profitability: Record<string, number | null>;
  balance: Record<string, number | null>;
  share_stats: Record<string, number | null>;
  dividend: Record<string, number | null>;
}
export interface HolderRow { holder: string; shares: number | null; value: number | null; pct_held: number | null; pct_change?: number | null; }
export interface Holders {
  symbol: string; major: Record<string, number | null>;
  institutional: HolderRow[]; mutual_funds: HolderRow[];
}
export interface CompanyEarnings {
  symbol: string;
  history: { period: string; eps_actual: number | null; eps_estimate: number | null; surprise_pct: number | null }[];
  estimates: { period: string; avg: number | null; low: number | null; high: number | null; year_ago_eps: number | null; num_analysts: number | null; growth: number | null }[];
  revisions: Record<string, number | null>;
}
export interface MoverRow { symbol: string; price: number | null; change: number | null; change_pct: number | null; }
export interface ActiveRow { symbol: string; volume: number | null; trades: number | null; }
export interface Movers { gainers: MoverRow[]; losers: MoverRow[]; most_active: ActiveRow[]; }
export interface MktRow { symbol: string; name: string; price: number | null; change: number | null; change_pct: number | null; }
export interface MarketOverview { indices: MktRow[]; commodities: MktRow[]; rates_fx: MktRow[]; }

export interface AnalystAction {
  date: string; firm: string; to_grade: string; from_grade: string;
  action: string; target: number | null; prior_target: number | null;
}
export interface Analysts {
  symbol: string; price: number | null; recommendation: string | null;
  recommendation_mean: number | null; num_analysts: number | null;
  target_mean: number | null; target_high: number | null; target_low: number | null;
  target_median: number | null; implied_upside_pct: number | null;
  distribution: { strong_buy?: number; buy?: number; hold?: number; sell?: number; strong_sell?: number };
  actions: AnalystAction[]; source: string;
}

export interface StrategyLeg { type: string; side: string; strike: number; price: number | null; qty: number; }
export interface Strategy {
  symbol: string; preset: string; name: string; expiration: string | null; expirations: string[];
  spot: number; legs: StrategyLeg[]; net_premium: number; max_profit: number; max_loss: number;
  breakevens: number[]; curve: { price: number; pl: number }[]; freshness: Freshness; error?: string;
  max_profit_unbounded?: boolean; max_loss_unbounded?: boolean; price_range?: number[];
}
export interface CustomLegInput { type: "call" | "put" | "stock"; side: "long" | "short"; strike?: number; qty: number; }
export interface StrikeRow { strike: number; mid: number | null; iv: number | null; open_interest: number | null; itm: boolean; }
export interface StrikeChain {
  symbol: string; spot: number | null; expiration: string | null; expirations: string[];
  calls: StrikeRow[]; puts: StrikeRow[]; freshness: Freshness;
}

export interface FundingRow {
  coin: string; inst: string; funding_rate: number; annualized_pct: number;
  next_funding_time: number | null; price: number | null; volume_24h: number | null;
}
export interface FundingRates { rates: FundingRow[]; avg_annualized_pct: number | null; source: string; freshness: Freshness; }

export interface InsiderTxn {
  insider: string; position: string; shares: number | null; value: number | null;
  date: string; text: string; type: "buy" | "sell" | "other";
}
export interface InsiderRoster { name: string; position: string; recent: string; date: string; shares_owned: number | null; }
export interface Insiders {
  symbol: string; transactions: InsiderTxn[];
  summary: Record<string, { shares: number | null; trans: number | null }>;
  roster: InsiderRoster[]; recent_buys: number; recent_sells: number;
  sentiment: "Bullish" | "Bearish" | "Neutral"; source: string;
}

export interface Dividends {
  symbol: string; pays_dividend: boolean; price?: number | null;
  ttm_dividend?: number; forward_yield_pct?: number | null; cadence?: string;
  annual_growth_pct?: number | null; last_payment?: { date: string; amount: number };
  annual?: { year: number; total: number }[];
  history?: { date: string; amount: number }[]; source?: string;
}

export interface OIStrike { strike: number; call_oi: number; put_oi: number; }
export interface MaxPain {
  symbol: string; expiration: string | null; expirations: string[];
  spot: number | null; days_to_exp: number; max_pain: number | null;
  put_call_ratio: number | null; total_call_oi: number; total_put_oi: number;
  by_strike: OIStrike[]; freshness: Freshness;
}

export interface MonthStat { month: string; avg_return: number | null; positive_pct: number | null; samples: number; }
export interface Seasonality {
  symbol: string; months: string[]; years: number[];
  grid: { year: number; returns: (number | null)[] }[];
  monthly_stats: MonthStat[]; source: string; error?: string;
}

export interface CompareSeries {
  symbol: string; points: { time: number; value: number }[]; total_return_pct: number;
}
export interface Comparison {
  symbols: string[]; series: CompareSeries[]; lookback: number; rebased_to: number; source: string;
}

export interface CorrelationMatrix {
  symbols: string[]; matrix: (number | null)[][]; lookback: number;
  avg_correlation: number | null; source: string;
}

export interface SectorRow {
  symbol: string; sector: string; price: number;
  change_1d: number | null; change_1w: number | null; change_1m: number | null; change_3m: number | null;
}
export interface SectorHeatmap { sectors: SectorRow[]; benchmark: SectorRow | null; source: string; freshness: Freshness; }

export interface RiskHolding {
  symbol: string; weight_pct: number; market_value: number | null;
  unrealized_pl_pct: number | null; beta: number | null; annual_vol_pct: number | null;
}
export interface RiskReport {
  positions: number; equity: number; message?: string;
  cash_pct?: number; portfolio_beta?: number | null; annual_vol_pct?: number | null;
  var_95_daily_pct?: number | null; max_drawdown_pct?: number;
  concentration_hhi?: number; concentration_label?: string;
  holdings?: RiskHolding[];
}

export interface Alert {
  id: number; symbol: string; asset: string; op: string; threshold: number;
  note: string; created: number; triggered: number | null; last_price: number | null;
}

export interface Projection {
  horizon_days: number; expected: number; median?: number;
  p10: number; p25?: number; p75?: number; p90: number; prob_up: number;
}
export interface HorizonCall {
  horizon_days: number; direction: "BULLISH" | "BEARISH" | "NEUTRAL";
  score: number; accuracy_pct: number; conviction: string; conviction_samples: number;
  oos_hit_rate_pct: number; best_tier_accuracy_pct: number;
  quintile_spread_pct: number; oos_samples: number;
  signals: Record<string, number>; weights?: Record<string, number>;
}
export interface AuditTier { top_pct: number; n: number; accuracy_pct: number; }
export interface AuditCall {
  date: string; direction: "UP" | "DOWN"; signal: number;
  fwd_return_pct: number; correct: boolean;
  drivers: { name: string; value: number }[];
}
export interface AuditAttrib {
  name: string; net_help: number; in_correct: number; in_wrong: number;
}
export interface AuditSummary {
  symbol: string; horizon: number; n_events: number; base_accuracy_pct: number;
  tiers: AuditTier[]; best_tier: AuditTier;
  strongest_calls: AuditCall[];
  helpful_signals: AuditAttrib[]; misleading_signals: AuditAttrib[];
  dropped_features: string[]; verdict: string; disclaimer: string; error?: string;
}
export interface RankerRow {
  symbol: string; score?: number; model_score?: number; percentile: number;
  expected_edge_pct: number; bucket: "LONG" | "SHORT" | "—";
}
export interface Ranking {
  engine?: string; neutralized?: boolean; model?: string; as_of: string; horizon: number;
  mean_rank_ic: number; ic_information_ratio: number;
  decile_spread_pct: number; long_short_sharpe: number; long_short_ann_return_pct: number;
  ic_bull?: number; ic_bear?: number;
  deflated_sharpe?: number; dsr_significant?: boolean; dsr_threshold?: number; n_trials?: number;
  weights?: Record<string, number>; feature_importance?: Record<string, number>;
  longs: RankerRow[]; shorts: RankerRow[]; all: RankerRow[];
  universe_size: number; history_start: string; disclaimer: string; error?: string;
}
export interface SymbolPrediction {
  symbol: string; as_of: string; horizon: number; model: string;
  model_score: number; percentile: number; expected_edge_pct: number;
  bucket: "LONG" | "SHORT" | "—";
  factor_percentiles: Record<string, number>;
  feature_importance: Record<string, number>;
  mean_rank_ic: number; long_short_sharpe: number;
  deflated_sharpe?: number; dsr_significant?: boolean;
  disclaimer: string; error?: string;
}
export interface AutotraderStatus {
  paper_available: boolean; equity: number; high_water: number;
  drawdown_pct: number; in_market: boolean; dd_stop_pct: number; max_positions: number;
  log: { ts: string; kind: string; symbol: string; side: string; notional: number;
         reason: string; equity: number; order_id: string }[];
}
export interface RebalanceResult {
  action: string; dry_run?: boolean; equity?: number; horizon?: number;
  target?: string[]; sells?: string[]; buys?: string[]; per_name_notional?: number;
  orders?: { symbol: string; side: string; notional?: number; order_id: string }[];
  reason?: string; drawdown_pct?: number; note?: string; error?: string;
}
export interface RankerStat { cagr_pct: number; sharpe: number; max_dd_pct: number; total_x: number; }
export interface RankerBacktest {
  horizon: number; cost_bps: number; stop_pct: number; level: string;
  switches: number; stop_enabled: boolean;
  with_stop: RankerStat; no_stop: RankerStat; spy_buyhold: RankerStat;
  curve: { date: string; with_stop: number; no_stop: number; spy: number }[];
  error?: string;
}
export interface RiskManagedStat {
  cagr_pct: number; sharpe: number; sortino: number; max_dd_pct: number;
  calmar: number; ann_vol_pct: number; total_x: number;
}
export interface RiskManagedBacktest {
  horizon: number; cost_bps: number; target_vol: number; max_leverage: number;
  market_hedge: number; rf_annual: number; defensive: boolean;
  strategy: RiskManagedStat; baseline_ew: RiskManagedStat; spy_buyhold: RiskManagedStat;
  deflated_sharpe: number; dsr_significant: boolean;
  curve: { date: string; strategy: number; baseline: number; spy: number }[];
  disclaimer: string; error?: string;
}
export interface DiversifiedBacktest {
  horizon: number; target_vol: number | null;
  strategy: RiskManagedStat; spy_buyhold: RiskManagedStat;
  sleeves: Record<string, RiskManagedStat>;
  sleeve_correlations: Record<string, Record<string, number>>;
  deflated_sharpe: number; dsr_significant: boolean;
  curve: { date: string; strategy: number; spy: number }[];
  disclaimer: string; error?: string;
}
export interface Prediction {
  symbol: string; price: number; verdict: "BULLISH" | "BEARISH" | "NEUTRAL";
  score: number; confidence: number; accuracy_pct?: number; horizon_days?: number;
  conviction?: string; method?: string;
  signals: Record<string, number>;
  short_term?: HorizonCall | null; long_term?: HorizonCall | null;
  annualized_vol_pct: number; projections: Projection[]; disclaimer: string; error?: string;
}
