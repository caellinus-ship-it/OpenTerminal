import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { Layout } from "react-grid-layout";

export type PanelType =
  | "watchlist" | "chart" | "overview" | "crypto"
  | "yieldcurve" | "news" | "portfolio"
  | "fundamentals" | "forex" | "options" | "filings" | "macro"
  | "cryptochart" | "alerts" | "screener" | "backtest" | "predictor" | "audit" | "ranker" | "predict2" | "calendar"
  | "risk" | "sectors" | "correlation" | "compare" | "seasonality" | "maxpain" | "ivsurface" | "gex" | "bookdiff" | "volregime"
  | "earningsmove"
  | "dividends" | "insiders" | "funding" | "strategy" | "analysts"
  | "orderbook" | "globalbook" | "tape"
  | "keystats" | "holders" | "earnings" | "movers" | "marketoverview" | "copilot";

export interface PanelInstance {
  id: string;
  type: PanelType;
  title: string;
}

// Link channels (like Bloomberg's colored link groups). Panels on the same
// channel share a symbol; "off" = the panel is independent (its own symbol).
export type LinkChannel =
  | "1" | "2" | "3" | "4" | "5" | "6" | "7" | "8" | "9" | "10" | "off";
export const LINK_CHANNELS: LinkChannel[] =
  ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10"];
export const LINK_COLORS: Record<LinkChannel, string> = {
  "1": "#f5a623", "2": "#22d3ee", "3": "#c084fc", "4": "#16c784", "5": "#ea3943",
  "6": "#4da6ff", "7": "#f472b6", "8": "#a3e635", "9": "#fb923c", "10": "#2dd4bf",
  off: "#3a3f47",
};

interface TerminalState {
  channels: Record<string, string>;  // current symbol per link channel (1..10)
  activeSymbol: string;            // currently focused equity/general symbol
  activeCrypto: string;           // currently focused crypto product
  watchlist: string[];
  cryptoWatchlist: string[];      // coins shown in the crypto panel
  panels: PanelInstance[];
  layout: Layout[];
  panelSymbols: Record<string, string>;  // per-panel symbol (when link is "off")
  panelLinks: Record<string, LinkChannel>; // which channel each panel listens on
  tickerStrip: string[];                  // symbols shown in the top ticker strip

  setActiveSymbol: (s: string) => void;     // sets channel A (back-compat)
  setActiveCrypto: (s: string) => void;
  setChannelSymbol: (ch: LinkChannel, s: string) => void;
  setPanelLink: (id: string, ch: LinkChannel) => void;
  addTickerSymbol: (s: string) => void;
  removeTickerSymbol: (s: string) => void;
  addToWatchlist: (s: string) => void;
  removeFromWatchlist: (s: string) => void;
  addCrypto: (s: string) => void;
  removeCrypto: (s: string) => void;
  addPanel: (type: PanelType) => void;
  addPanels: (types: PanelType[]) => void;
  removePanel: (id: string) => void;
  setLayout: (l: Layout[]) => void;
  resetLayout: () => void;
  healLayout: () => void;
  setPanelSymbol: (id: string, symbol: string) => void;
}

// Human-readable default titles for panels added from the menu.
export const PANEL_TITLES: Record<PanelType, string> = {
  watchlist: "Watchlist", chart: "Chart", overview: "Overview · DES",
  crypto: "Crypto · LIVE", yieldcurve: "US Yield Curve", news: "News",
  portfolio: "Portfolio", fundamentals: "Fundamentals", forex: "Forex",
  options: "Options + Greeks", filings: "SEC Filings", macro: "Macro Dashboard",
  cryptochart: "Crypto Chart", alerts: "Alerts",
  screener: "Screener", backtest: "Backtester", predictor: "★ Predictor",
  audit: "Predictor Reality Check", ranker: "★ Factor Ranker",
  predict2: "★ Model Prediction",
  calendar: "Earnings Calendar", risk: "Risk Analytics", sectors: "Sector Heatmap",
  correlation: "Correlation Matrix", compare: "Compare", seasonality: "Seasonality",
  maxpain: "Max Pain / OI", ivsurface: "IV Surface", gex: "★ Gamma Exposure",
  bookdiff: "★ Book vs Model", volregime: "★ Vol Regime", copilot: "★ Copilot",
  earningsmove: "★ Earnings Move",
  dividends: "Dividends", insiders: "Insider Trading",
  funding: "Crypto Funding", strategy: "Options Strategy", analysts: "Analyst Ratings",
  orderbook: "Order Book", globalbook: "Global Order Book", tape: "Market Tape",
  keystats: "Key Statistics", holders: "Ownership", earnings: "Earnings",
  movers: "Market Movers", marketoverview: "Market Overview",
};

// Default panel width per type (grid columns, 12 total).
const PANEL_W: Partial<Record<PanelType, number>> = {
  chart: 6, cryptochart: 6, compare: 6, backtest: 6, strategy: 6,
  portfolio: 6, seasonality: 6, correlation: 5, macro: 5, news: 5, audit: 5,
  ranker: 6, ivsurface: 6, copilot: 5, gex: 5, bookdiff: 5, volregime: 4, earningsmove: 5,
};

// Default row height. Every panel used to open at h=8, which clipped the
// content-dense ones (the IV surface's expiry×moneyness grid showed a single
// row before the user had to resize it by hand).
const PANEL_H: Partial<Record<PanelType, number>> = {
  ivsurface: 13, ranker: 16, audit: 12, strategy: 11, predictor: 12, copilot: 14, gex: 15, bookdiff: 13, volregime: 11,
  earningsmove: 15,
};
const DEFAULT_H = 8;

const COLS = 12;

// Find the first free slot for a w×h panel, scanning top-to-bottom then
// left-to-right, so new panels tuck into open space at the top and flow across
// instead of always stacking at the bottom-left.
function findSlot(layout: Layout[], w: number, h: number): { x: number; y: number } {
  const occupied = (x: number, y: number) =>
    layout.some((l) =>
      x < l.x + l.w && x + w > l.x && y < l.y + l.h && y + h > l.y);
  const maxY = layout.reduce((m, l) => Math.max(m, l.y + l.h), 0);
  for (let y = 0; y <= maxY; y++) {
    for (let x = 0; x <= COLS - w; x++) {
      if (!occupied(x, y)) return { x, y };
    }
  }
  return { x: 0, y: maxY };
}

// Strip non-finite / invalid coords that older builds persisted (y: Infinity
// serialized to null and broke positioning + dragging).
function sanitizeLayout(layout: Layout[], panels: PanelInstance[]): Layout[] {
  const ids = new Set(panels.map((p) => p.id));
  const clean: Layout[] = [];
  let nextY = 0;
  for (const p of panels) {
    const found = layout.find((l) => l.i === p.id);
    const w = found && Number.isFinite(found.w) ? found.w : (PANEL_W[p.type] ?? 4);
    const h = found && Number.isFinite(found.h) ? found.h : 8;
    const x = found && Number.isFinite(found.x) ? found.x : 0;
    const y = found && Number.isFinite(found.y) ? (found.y as number) : nextY;
    clean.push({ i: p.id, x, y, w, h });
    nextY = Math.max(nextY, y + h);
  }
  return clean.filter((l) => ids.has(l.i));
}

const DEFAULT_PANELS: PanelInstance[] = [
  { id: "watchlist-1", type: "watchlist", title: "Watchlist" },
  { id: "chart-1", type: "chart", title: "Chart" },
  { id: "overview-1", type: "overview", title: "Overview · DES" },
  { id: "crypto-1", type: "crypto", title: "Crypto · LIVE" },
  { id: "news-1", type: "news", title: "News" },
  { id: "yieldcurve-1", type: "yieldcurve", title: "US Yield Curve" },
  { id: "portfolio-1", type: "portfolio", title: "Portfolio · Alpaca Paper" },
];

const DEFAULT_LAYOUT: Layout[] = [
  { i: "watchlist-1", x: 0, y: 0, w: 3, h: 8 },
  { i: "chart-1", x: 3, y: 0, w: 6, h: 8 },
  { i: "overview-1", x: 9, y: 0, w: 3, h: 8 },
  { i: "crypto-1", x: 0, y: 8, w: 4, h: 7 },
  { i: "news-1", x: 4, y: 8, w: 5, h: 7 },
  { i: "yieldcurve-1", x: 9, y: 8, w: 3, h: 7 },
  { i: "portfolio-1", x: 0, y: 15, w: 12, h: 6 },
];

// All panels start neutral (unlinked / "off"); the user links what they want.
const DEFAULT_LINKS: Record<string, LinkChannel> = {};
const DEFAULT_CHANNELS: Record<string, string> = {
  "1": "AAPL", "2": "MSFT", "3": "NVDA", "4": "TSLA", "5": "AMZN",
  "6": "GOOGL", "7": "META", "8": "SPY", "9": "QQQ", "10": "AMD",
};
// Curated majors actually live on Coinbase Exchange (verified against
// /products — MATIC-USD was dropped here because Coinbase delisted it when
// Polygon rebranded to POL; MATIC-USD 400s on every quote call now).
// This is just the OUT-OF-BOX default — SymbolInput's search already covers
// all ~400 Coinbase USD pairs, so anything not listed here is still one
// search away, not missing.
const DEFAULT_CRYPTO = [
  "BTC-USD", "ETH-USD", "SOL-USD", "XRP-USD", "BNB-USD", "DOGE-USD", "ADA-USD",
  "TON-USD", "AVAX-USD", "SHIB-USD", "LINK-USD", "DOT-USD", "POL-USD", "LTC-USD",
  "BCH-USD", "ATOM-USD", "UNI-USD", "APT-USD", "ARB-USD", "OP-USD", "NEAR-USD",
  "FIL-USD", "ETC-USD", "ICP-USD", "XLM-USD", "HBAR-USD", "SUI-USD", "INJ-USD",
  "TIA-USD", "SEI-USD", "RENDER-USD", "AAVE-USD", "ALGO-USD", "VET-USD",
  "GRT-USD", "IMX-USD",
];

// Normalize free-typed crypto input to a Coinbase product id (BTC -> BTC-USD).
function cryptoProduct(s: string): string {
  const u = s.toUpperCase().replace("/", "-");
  return u.includes("-") ? u : `${u}-USD`;
}

let panelSeq = 100;

export const useStore = create<TerminalState>()(
  persist(
    (set) => ({
      channels: { ...DEFAULT_CHANNELS },
      activeSymbol: "AAPL",
      activeCrypto: "BTC-USD",
      watchlist: ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AMD",
                  "SPY", "QQQ", "JPM", "NFLX"],
      cryptoWatchlist: [...DEFAULT_CRYPTO],
      panels: DEFAULT_PANELS,
      layout: DEFAULT_LAYOUT,
      panelSymbols: {},
      panelLinks: { ...DEFAULT_LINKS },
      tickerStrip: ["SPY", "QQQ", "DIA", "IWM", "AAPL", "MSFT", "NVDA", "AMZN",
                    "GOOGL", "META", "TSLA", "AMD", "JPM", "BTC-USD", "ETH-USD", "SOL-USD"],

      setActiveSymbol: (s) =>
        set((st) => ({
          activeSymbol: s.toUpperCase(),
          channels: { ...st.channels, "1": s.toUpperCase() },
        })),
      setActiveCrypto: (s) => set({ activeCrypto: s.toUpperCase() }),
      setChannelSymbol: (ch, s) =>
        set((st) => (ch === "off" ? st : { channels: { ...st.channels, [ch]: s.toUpperCase() } })),
      setPanelLink: (id, ch) =>
        set((st) => ({ panelLinks: { ...st.panelLinks, [id]: ch } })),
      addTickerSymbol: (s) =>
        set((st) => st.tickerStrip.includes(s.toUpperCase()) ? st
          : { tickerStrip: [...st.tickerStrip, s.toUpperCase()] }),
      removeTickerSymbol: (s) =>
        set((st) => ({ tickerStrip: st.tickerStrip.filter((x) => x !== s) })),
      addToWatchlist: (s) =>
        set((st) =>
          st.watchlist.includes(s.toUpperCase())
            ? st
            : { watchlist: [...st.watchlist, s.toUpperCase()] }
        ),
      removeFromWatchlist: (s) =>
        set((st) => ({ watchlist: st.watchlist.filter((x) => x !== s) })),
      addCrypto: (s) =>
        set((st) => {
          const p = cryptoProduct(s);
          return st.cryptoWatchlist.includes(p) ? st
            : { cryptoWatchlist: [...st.cryptoWatchlist, p] };
        }),
      removeCrypto: (s) =>
        set((st) => ({ cryptoWatchlist: st.cryptoWatchlist.filter((x) => x !== s) })),
      addPanel: (type) =>
        set((st) => {
          const id = `${type}-${panelSeq++}`;
          const w = PANEL_W[type] ?? 4, h = PANEL_H[type] ?? DEFAULT_H;
          // tuck into the first open slot (top → across) instead of bottom-left
          const { x, y } = findSlot(st.layout, w, h);
          return {
            panels: [...st.panels, { id, type, title: PANEL_TITLES[type] ?? type }],
            layout: [...st.layout, { i: id, x, y, w, h }],
            // new panels start neutral (unlinked)
            panelLinks: { ...st.panelLinks, [id]: "off" },
          };
        }),
      addPanels: (types) =>
        set((st) => {
          const panels = [...st.panels];
          const layout = [...st.layout];
          const panelLinks = { ...st.panelLinks };
          for (const type of types) {
            const id = `${type}-${panelSeq++}`;
            const w = PANEL_W[type] ?? 4, h = PANEL_H[type] ?? DEFAULT_H;
            const { x, y } = findSlot(layout, w, h);
            panels.push({ id, type, title: PANEL_TITLES[type] ?? type });
            layout.push({ i: id, x, y, w, h });
            panelLinks[id] = "off";
          }
          return { panels, layout, panelLinks };
        }),
      removePanel: (id) =>
        set((st) => {
          const ps = { ...st.panelSymbols }; delete ps[id];
          const pl = { ...st.panelLinks }; delete pl[id];
          return {
            panels: st.panels.filter((p) => p.id !== id),
            layout: st.layout.filter((l) => l.i !== id),
            panelSymbols: ps, panelLinks: pl,
          };
        }),
      setLayout: (l) => set({ layout: l }),
      resetLayout: () => set({ panels: DEFAULT_PANELS, layout: DEFAULT_LAYOUT, panelSymbols: {}, panelLinks: { ...DEFAULT_LINKS } }),
      // Repair any corrupt coords in the live (in-memory) layout without a reload.
      healLayout: () => set((st) => ({ layout: sanitizeLayout(st.layout, st.panels) })),
      setPanelSymbol: (id, symbol) =>
        set((st) => ({ panelSymbols: { ...st.panelSymbols, [id]: symbol.toUpperCase() } })),
    }),
    {
      name: "openterminal-layout",
      version: 5, // bumped: order entry removed, "trade" is no longer a panel type
      migrate: (persisted: any, version) => {
        if (!persisted) return persisted;
        if (version < 4) {
          // reset to clean defaults so link/channel state is coherent
          return { ...persisted, panels: DEFAULT_PANELS, layout: DEFAULT_LAYOUT,
                   panelLinks: { ...DEFAULT_LINKS }, panelSymbols: {},
                   channels: { ...DEFAULT_CHANNELS } };
        }
        if (version < 5) {
          // The Trade panel is gone. Drop any saved instance — leaving it would
          // resolve to an undefined component and blank the whole grid. The rest
          // of the layout is preserved.
          const dropped = new Set(
            (persisted.panels ?? [])
              .filter((p: any) => p?.type === "trade")
              .map((p: any) => p.id)
          );
          if (dropped.size === 0) return persisted;
          const keep = <T,>(obj: Record<string, T> = {}) =>
            Object.fromEntries(Object.entries(obj).filter(([id]) => !dropped.has(id)));
          return {
            ...persisted,
            panels: (persisted.panels ?? []).filter((p: any) => !dropped.has(p.id)),
            layout: (persisted.layout ?? []).filter((l: any) => !dropped.has(l.i)),
            panelLinks: keep(persisted.panelLinks),
            panelSymbols: keep(persisted.panelSymbols),
          };
        }
        return persisted;
      },
      // defensively sanitize on every rehydrate (covers any stray bad coords)
      onRehydrateStorage: () => (state) => {
        if (state) state.layout = sanitizeLayout(state.layout, state.panels);
      },
    }
  )
);

// A panel's link channel (defaults to "off" / neutral if unset).
export function usePanelLink(panelId?: string): [LinkChannel, (ch: LinkChannel) => void] {
  const link = useStore((s) => (panelId ? (s.panelLinks[panelId] ?? "off") : "off"));
  const setLink = useStore((s) => s.setPanelLink);
  return [link, (ch) => panelId && setLink(panelId, ch)];
}

// Per-panel equity symbol. If the panel is on a link channel, it shares that
// channel's symbol (clicking the watchlist on the same channel updates it).
// If "off" and the user hasn't pinned a symbol on this panel yet, it tracks
// the shared `activeSymbol` global — the same fallback pattern usePanelCrypto
// already used, and what makes the ~9 "click a row to jump the chart" spots
// (command palette, movers, sectors, screener, calendar, risk holdings, tape,
// order book, ticker strip) actually do something visible by default instead
// of silently writing to link channel 1 with nothing listening on it.
export function usePanelSymbol(panelId?: string): [string, (s: string) => void] {
  const link = useStore((s) => (panelId ? (s.panelLinks[panelId] ?? "off") : "off"));
  const channelSym = useStore((s) => (link !== "off" ? s.channels[link] : undefined));
  const own = useStore((s) => (panelId ? s.panelSymbols[panelId] : undefined));
  const global = useStore((s) => s.activeSymbol);
  const setChannel = useStore((s) => s.setChannelSymbol);
  const setPanel = useStore((s) => s.setPanelSymbol);
  // linked panels follow their channel's symbol; neutral panels use their own
  // pinned symbol if they have one, else follow the shared active symbol.
  const symbol = (link !== "off" ? channelSym : own) ?? global;
  const setSymbol = (s: string) => {
    if (link !== "off") setChannel(link, s);
    else if (panelId) setPanel(panelId, s);
  };
  return [symbol, setSymbol];
}

// Per-panel crypto product. Crypto follows the same channel link, but its own
// symbol space (activeCrypto for channel default).
export function usePanelCrypto(panelId?: string): [string, (s: string) => void] {
  const link = useStore((s) => (panelId ? (s.panelLinks[panelId] ?? "off") : "off"));
  const own = useStore((s) => (panelId ? s.panelSymbols[panelId] : undefined));
  const global = useStore((s) => s.activeCrypto);
  const setGlobal = useStore((s) => s.setActiveCrypto);
  const setPanel = useStore((s) => s.setPanelSymbol);
  const symbol = own ?? global;
  const setSymbol = (s: string) => {
    if (link === "off" && panelId) setPanel(panelId, s);
    else setGlobal(s);
  };
  return [symbol, setSymbol];
}
