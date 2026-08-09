import { useQuery } from "@tanstack/react-query";
import RGL, { WidthProvider, type Layout } from "react-grid-layout";
import { useEffect, useRef, useState } from "react";
import { api } from "./lib/api";

// WidthProvider auto-measures the container so panels lay out side-by-side
// reliably (no manual width math, no overlap on resize).
const GridLayout = WidthProvider(RGL);
import { useStore, type PanelType } from "./store/useStore";
import { CommandPalette } from "./components/CommandPalette";
import { Panel } from "./components/Panel";
import { TickerStrip } from "./components/TickerStrip";
import { WatchlistPanel } from "./panels/WatchlistPanel";
import { ChartPanel } from "./panels/ChartPanel";
import { OverviewPanel } from "./panels/OverviewPanel";
import { CryptoPanel } from "./panels/CryptoPanel";
import { YieldCurvePanel } from "./panels/YieldCurvePanel";
import { NewsPanel } from "./panels/NewsPanel";
import { PortfolioPanel } from "./panels/PortfolioPanel";
import { FundamentalsPanel } from "./panels/FundamentalsPanel";
import { ForexPanel } from "./panels/ForexPanel";
import { OptionsPanel } from "./panels/OptionsPanel";
import { FilingsPanel } from "./panels/FilingsPanel";
import { MacroPanel } from "./panels/MacroPanel";
import { TradePanel } from "./panels/TradePanel";
import { CryptoChartPanel } from "./panels/CryptoChartPanel";
import { AlertsPanel } from "./panels/AlertsPanel";
import { ScreenerPanel } from "./panels/ScreenerPanel";
import { BacktestPanel } from "./panels/BacktestPanel";
import { PredictorPanel } from "./panels/PredictorPanel";
import { AuditPanel } from "./panels/AuditPanel";
import { RankerPanel } from "./panels/RankerPanel";
import { ModelPredictPanel } from "./panels/ModelPredictPanel";
import { CalendarPanel } from "./panels/CalendarPanel";
import { RiskPanel } from "./panels/RiskPanel";
import { SectorPanel } from "./panels/SectorPanel";
import { CorrelationPanel } from "./panels/CorrelationPanel";
import { ComparePanel } from "./panels/ComparePanel";
import { SeasonalityPanel } from "./panels/SeasonalityPanel";
import { MaxPainPanel } from "./panels/MaxPainPanel";
import { IVSurfacePanel } from "./panels/IVSurfacePanel";
import { CopilotPanel } from "./panels/CopilotPanel";
import { GexPanel } from "./panels/GexPanel";
import { BookDiffPanel } from "./panels/BookDiffPanel";
import { VolRegimePanel } from "./panels/VolRegimePanel";
import { EarningsMovePanel } from "./panels/EarningsMovePanel";
import { DividendsPanel } from "./panels/DividendsPanel";
import { InsidersPanel } from "./panels/InsidersPanel";
import { FundingPanel } from "./panels/FundingPanel";
import { StrategyPanel } from "./panels/StrategyPanel";
import { AnalystsPanel } from "./panels/AnalystsPanel";
import { OrderBookPanel } from "./panels/OrderBookPanel";
import { GlobalOrderBookPanel } from "./panels/GlobalOrderBookPanel";
import { TapePanel } from "./panels/TapePanel";
import { KeyStatsPanel } from "./panels/KeyStatsPanel";
import { HoldersPanel } from "./panels/HoldersPanel";
import { EarningsPanel } from "./panels/EarningsPanel";
import { MoversPanel } from "./panels/MoversPanel";
import { MarketOverviewPanel } from "./panels/MarketOverviewPanel";
import { PanelSymbolSearch } from "./components/PanelSymbolSearch";
import { PanelLinkControl } from "./components/PanelLinkControl";
import { PanelLauncher } from "./components/PanelLauncher";
import { openAlertStream } from "./lib/ws";
import { fmtPrice, fmtPct, deltaClass } from "./lib/format";

// Panels whose content is driven by a single ticker get a per-panel search bar.
const EQUITY_SYMBOL_PANELS = new Set<PanelType>([
  "overview", "fundamentals", "options", "maxpain", "ivsurface", "gex", "strategy",
  "predictor", "audit", "predict2", "seasonality", "dividends", "insiders", "analysts",
  "filings", "backtest", "keystats", "holders", "earnings", "earningsmove",
]);
const CRYPTO_SYMBOL_PANELS = new Set<PanelType>(["cryptochart"]);
// The unified Chart + Trade search both stocks and crypto in one list.
const ALL_SYMBOL_PANELS = new Set<PanelType>(["chart", "trade"]);
// Panels that participate in link channels (symbol panels + the watchlist source).
const LINKABLE_PANELS = new Set<PanelType>([...EQUITY_SYMBOL_PANELS, ...ALL_SYMBOL_PANELS, "watchlist"]);

const PANEL_COMPONENTS: Record<PanelType, (props: { panelId?: string }) => JSX.Element> = {
  watchlist: WatchlistPanel,
  chart: ChartPanel,
  overview: OverviewPanel,
  crypto: CryptoPanel,
  yieldcurve: YieldCurvePanel,
  news: NewsPanel,
  portfolio: PortfolioPanel,
  fundamentals: FundamentalsPanel,
  forex: ForexPanel,
  options: OptionsPanel,
  filings: FilingsPanel,
  macro: MacroPanel,
  trade: TradePanel,
  cryptochart: CryptoChartPanel,
  alerts: AlertsPanel,
  screener: ScreenerPanel,
  backtest: BacktestPanel,
  predictor: PredictorPanel,
  audit: AuditPanel,
  ranker: RankerPanel,
  predict2: ModelPredictPanel,
  calendar: CalendarPanel,
  risk: RiskPanel,
  sectors: SectorPanel,
  correlation: CorrelationPanel,
  compare: ComparePanel,
  seasonality: SeasonalityPanel,
  maxpain: MaxPainPanel,
  ivsurface: IVSurfacePanel,
  gex: GexPanel,
  bookdiff: BookDiffPanel,
  volregime: VolRegimePanel,
  earningsmove: EarningsMovePanel,
  copilot: CopilotPanel,
  dividends: DividendsPanel,
  insiders: InsidersPanel,
  funding: FundingPanel,
  strategy: StrategyPanel,
  analysts: AnalystsPanel,
  orderbook: OrderBookPanel,
  globalbook: GlobalOrderBookPanel,
  tape: TapePanel,
  keystats: KeyStatsPanel,
  holders: HoldersPanel,
  earnings: EarningsPanel,
  movers: MoversPanel,
  marketoverview: MarketOverviewPanel,
};

function TopBar({ onAddPanel }: { onAddPanel: () => void }) {
  const resetLayout = useStore((s) => s.resetLayout);
  const { data: status } = useQuery({ queryKey: ["status"], queryFn: api.status });
  const { data: acct } = useQuery({
    queryKey: ["account"], queryFn: api.account, retry: false, refetchInterval: 15000,
  });

  const dayPL = acct ? acct.equity - acct.last_equity : 0;
  const dayPct = acct && acct.last_equity ? (dayPL / acct.last_equity) * 100 : 0;

  return (
    <div className="flex items-center justify-between border-b border-term-border bg-gradient-to-b from-[#161920] to-term-head px-3 py-2">
      <div className="flex items-center gap-5">
        <span className="text-sm font-bold tracking-tight text-term-accent">◈ OpenTerminal</span>
        {acct && (
          <div className="flex items-baseline gap-2 rounded-md bg-term-bg/60 px-2.5 py-1">
            <span className="text-[10px] uppercase tracking-wide text-term-dim">Portfolio</span>
            <span className="tnum text-sm font-bold">${fmtPrice(acct.equity)}</span>
            <span className={`tnum text-xs font-semibold ${deltaClass(dayPL)}`}>
              {dayPL >= 0 ? "▲" : "▼"} ${fmtPrice(Math.abs(dayPL))} ({fmtPct(dayPct)})
            </span>
            <span className="text-[10px] text-term-dim">today</span>
          </div>
        )}
      </div>
      <div className="flex items-center gap-2">
        <CommandPalette />
        <button onClick={onAddPanel}
                className="rounded-md bg-term-accent px-3 py-1.5 text-xs font-bold text-black hover:brightness-110">
          ＋ Add Panel
        </button>
        <button onClick={resetLayout}
                className="rounded-md border border-term-border bg-term-panel px-2.5 py-1.5 text-xs text-term-dim hover:text-term-accent"
                title="Reset panels to the default layout">
          ⟳ Reset
        </button>
        {status && (
          <span className="rounded bg-term-up/10 px-2 py-1 text-[10px] font-semibold text-term-up">
            {status.alpaca_paper ? "PAPER" : "LIVE"}
          </span>
        )}
      </div>
    </div>
  );
}

interface AlertFlash { id: number; symbol: string; op: string; threshold: number; price: number; }

function useAlertNotifications() {
  const [toasts, setToasts] = useState<{ id: number; text: string }[]>([]);
  const [flash, setFlash] = useState<AlertFlash | null>(null);
  useEffect(() => {
    if ("Notification" in window && Notification.permission === "default") {
      Notification.requestPermission().catch(() => {});
    }
    const stop = openAlertStream((a) => {
      const text = `${a.symbol} ${a.op === "above" ? "≥" : "≤"} ${a.threshold} — now ${fmtPrice(a.price)}`;
      if ("Notification" in window && Notification.permission === "granted") {
        new Notification("◈ OpenTerminal alert", { body: text });
      }
      const id = Date.now();
      setToasts((t) => [...t, { id, text }]);
      setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 8000);
      // big red triangle overlay — auto-dismisses
      setFlash({ id, symbol: a.symbol, op: a.op, threshold: a.threshold, price: a.price });
      setTimeout(() => setFlash((f) => (f?.id === id ? null : f)), 4500);
    });
    return stop;
  }, []);
  return { toasts, flash, dismissFlash: () => setFlash(null) };
}

// Full-screen red triangle that flashes when a price alert fires.
function AlertTriangle({ flash, onDismiss }: { flash: AlertFlash; onDismiss: () => void }) {
  return (
    <div
      onClick={onDismiss}
      className="fixed inset-0 z-[80] flex flex-col items-center justify-center bg-black/40"
    >
      <div className="animate-pulse text-center">
        <div className="text-[180px] leading-none text-term-down drop-shadow-[0_0_30px_rgba(234,57,67,0.8)]">
          {flash.op === "above" ? "▲" : "▼"}
        </div>
        <div className="mt-2 text-3xl font-bold text-term-down">ALERT — {flash.symbol}</div>
        <div className="mt-1 text-lg text-term-text">
          {flash.op === "above" ? "≥" : "≤"} {fmtPrice(flash.threshold)} · now ${fmtPrice(flash.price)}
        </div>
        <div className="mt-3 text-xs text-term-dim">click to dismiss</div>
      </div>
    </div>
  );
}

export default function App() {
  const { panels, layout, setLayout } = useStore();
  const healLayout = useStore((s) => s.healLayout);
  const { toasts, flash, dismissFlash } = useAlertNotifications();
  const [launcher, setLauncher] = useState(false);

  // Repair any corrupted persisted coords (e.g. legacy y:null) on load so
  // panels position correctly and stay draggable.
  useEffect(() => { healLayout(); }, [healLayout]);

  return (
    <div className="flex h-full flex-col">
      <TopBar onAddPanel={() => setLauncher(true)} />
      {launcher && <PanelLauncher onClose={() => setLauncher(false)} />}
      <TickerStrip />
      <div className="flex-1 overflow-auto p-1">
        <GridLayout
          className="layout"
          layout={layout}
          cols={12}
          rowHeight={28}
          margin={[6, 6]}
          draggableHandle=".panel-drag"
          draggableCancel=".no-drag"
          compactType="vertical"
          isResizable
          resizeHandles={["s", "w", "e", "n", "sw", "nw", "se", "ne"]}
          onLayoutChange={(l: Layout[]) => setLayout(l)}
        >
          {panels.map((p) => {
            const Body = PANEL_COMPONENTS[p.type];
            const symbolControl = ALL_SYMBOL_PANELS.has(p.type)
              ? <PanelSymbolSearch panelId={p.id} asset="all" />
              : EQUITY_SYMBOL_PANELS.has(p.type)
              ? <PanelSymbolSearch panelId={p.id} asset="equity" />
              : CRYPTO_SYMBOL_PANELS.has(p.type)
              ? <PanelSymbolSearch panelId={p.id} asset="crypto" />
              : undefined;
            const linkControl = LINKABLE_PANELS.has(p.type)
              ? <PanelLinkControl panelId={p.id} />
              : undefined;
            return (
              <div key={p.id}>
                <Panel id={p.id} title={p.title} symbolControl={symbolControl} linkControl={linkControl}>
                  <Body panelId={p.id} />
                </Panel>
              </div>
            );
          })}
        </GridLayout>
      </div>
      {flash && <AlertTriangle flash={flash} onDismiss={dismissFlash} />}
      <div className="pointer-events-none fixed bottom-3 right-3 z-50 flex flex-col gap-2">
        {toasts.map((t) => (
          <div key={t.id} className="pointer-events-auto rounded-md border border-term-accent/40 bg-term-panel px-3 py-2 text-xs shadow-xl">
            <span className="font-bold text-term-accent">◈ Alert  </span>{t.text}
          </div>
        ))}
      </div>
    </div>
  );
}
