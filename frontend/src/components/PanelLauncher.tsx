import { useEffect, useState } from "react";
import { useStore, type PanelType } from "../store/useStore";

interface Item { type: PanelType; label: string; desc: string; }
interface Category { name: string; color: string; items: Item[]; }

const CATEGORIES: Category[] = [
  {
    name: "Charts & Quotes", color: "#f5a623", items: [
      { type: "chart", label: "Chart", desc: "Candles + indicators, stocks & crypto" },
      { type: "watchlist", label: "Watchlist", desc: "Live quotes, click to link" },
      { type: "compare", label: "Compare", desc: "Relative strength overlay" },
      { type: "overview", label: "Overview", desc: "Company snapshot (DES)" },
    ],
  },
  {
    name: "Research", color: "#4da6ff", items: [
      { type: "bookdiff", label: "★ Book vs Model", desc: "Where your book disagrees" },
      { type: "volregime", label: "★ Vol Regime", desc: "VIX term structure" },
      { type: "copilot", label: "★ Copilot", desc: "Ask questions about your data" },
      { type: "predictor", label: "★ Predictor", desc: "Multi-signal + Monte Carlo" },
      { type: "ranker", label: "★ Factor Ranker", desc: "Cross-sectional model + paper trading" },
      { type: "predict2", label: "★ Model Prediction", desc: "Per-stock model call + factors" },
      { type: "audit", label: "Predictor Reality Check", desc: "Past calls vs what happened" },
      { type: "keystats", label: "Key Statistics", desc: "All valuation & financial metrics" },
      { type: "fundamentals", label: "Fundamentals", desc: "Income / balance / cash flow" },
      { type: "earnings", label: "Earnings", desc: "Surprises, estimates, revisions" },
      { type: "analysts", label: "Analysts", desc: "Ratings & price targets" },
      { type: "holders", label: "Ownership", desc: "Institutions, funds, insiders %" },
      { type: "dividends", label: "Dividends", desc: "Yield, history, growth" },
      { type: "insiders", label: "Insiders", desc: "Form 4 buys & sells" },
      { type: "filings", label: "SEC Filings", desc: "10-K / 10-Q / 8-K" },
      { type: "seasonality", label: "Seasonality", desc: "Monthly returns heatmap" },
      { type: "screener", label: "Screener", desc: "Filter the universe" },
      { type: "backtest", label: "Backtester", desc: "SMA crossover vs B&H" },
    ],
  },
  {
    name: "Options", color: "#c084fc", items: [
      { type: "options", label: "Option Chain", desc: "Greeks + IV" },
      { type: "maxpain", label: "Max Pain / OI", desc: "Open-interest ladder" },
      { type: "ivsurface", label: "IV Surface", desc: "Vol across strikes × expiries" },
      { type: "gex", label: "★ Gamma Exposure", desc: "Dealer gamma + flip point" },
      { type: "earningsmove", label: "★ Earnings Move", desc: "Implied vs actual move history" },
      { type: "strategy", label: "Strategy", desc: "Spreads + payoff diagram" },
    ],
  },
  {
    name: "Crypto", color: "#16c784", items: [
      { type: "crypto", label: "Crypto Watchlist", desc: "Live coins + order book" },
      { type: "funding", label: "Funding Rates", desc: "Perp funding sentiment" },
      { type: "orderbook", label: "Order Book", desc: "Depth ladder, stock or coin" },
      { type: "globalbook", label: "Global Book", desc: "Best bid/ask, whole list" },
      { type: "tape", label: "Market Tape", desc: "Live buys & sells" },
    ],
  },
  {
    name: "Macro & Markets", color: "#22d3ee", items: [
      { type: "marketoverview", label: "Market Overview", desc: "Indices, commodities, rates" },
      { type: "movers", label: "Market Movers", desc: "Gainers / losers / most active" },
      { type: "sectors", label: "Sector Heatmap", desc: "Market breadth" },
      { type: "correlation", label: "Correlation", desc: "Watchlist matrix" },
      { type: "macro", label: "Macro", desc: "CPI, GDP, rates" },
      { type: "yieldcurve", label: "Yield Curve", desc: "US Treasuries" },
      { type: "forex", label: "Forex", desc: "Major & cross rates" },
      { type: "news", label: "News", desc: "Live aggregated feed" },
      { type: "calendar", label: "Calendar", desc: "Earnings dates" },
    ],
  },
  {
    name: "Trading", color: "#ea3943", items: [
      { type: "portfolio", label: "Portfolio", desc: "Alpaca paper positions" },
      { type: "trade", label: "Trade", desc: "Buy / sell / close (paper)" },
      { type: "risk", label: "Risk", desc: "Beta, VaR, drawdown" },
      { type: "alerts", label: "Alerts", desc: "Price alerts + notifications" },
    ],
  },
];

export function PanelLauncher({ onClose }: { onClose: () => void }) {
  const addPanel = useStore((s) => s.addPanel);
  const addPanels = useStore((s) => s.addPanels);
  const [q, setQ] = useState("");

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const add = (t: PanelType) => { addPanel(t); onClose(); };
  const openAll = () => {
    addPanels(CATEGORIES.flatMap((c) => c.items.map((it) => it.type)));
    onClose();
  };
  const ql = q.trim().toLowerCase();
  const cats = CATEGORIES
    .map((c) => ({ ...c, items: c.items.filter((it) => !ql || it.label.toLowerCase().includes(ql) || it.desc.toLowerCase().includes(ql)) }))
    .filter((c) => c.items.length > 0);

  return (
    <div className="fixed inset-0 z-[60] flex items-start justify-center bg-black/60 pt-16" onClick={onClose}>
      <div className="w-[860px] max-w-[94vw] rounded-xl border border-term-border bg-term-panel shadow-2xl"
           onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-2 border-b border-term-border px-4 py-2.5">
          <span className="text-sm font-bold text-term-accent">＋ Add Panel</span>
          <input autoFocus value={q} onChange={(e) => setQ(e.target.value)}
            placeholder="search panels…"
            className="ml-2 flex-1 bg-term-head px-3 py-1.5 text-sm outline-none placeholder:text-term-dim" />
          <button onClick={openAll}
            className="rounded-md bg-term-accent px-3 py-1.5 text-xs font-bold text-black hover:brightness-110"
            title="Add one of every panel">Open All</button>
          <button onClick={onClose} className="text-term-dim hover:text-term-text">✕</button>
        </div>
        <div className="max-h-[70vh] overflow-auto p-4">
          <div className="grid grid-cols-2 gap-x-6 gap-y-4 lg:grid-cols-3">
            {cats.map((c) => (
              <div key={c.name}>
                <div className="mb-1.5 flex items-center gap-1.5">
                  <span className="inline-block h-2 w-2 rounded-full" style={{ background: c.color }} />
                  <span className="text-[11px] font-bold uppercase tracking-wide text-term-dim">{c.name}</span>
                </div>
                <div className="flex flex-col gap-1">
                  {c.items.map((it) => (
                    <button key={it.type} onClick={() => add(it.type)}
                      className="group rounded-md border border-transparent px-2 py-1.5 text-left hover:border-term-border hover:bg-term-head">
                      <div className="text-xs font-semibold text-term-text group-hover:text-term-accent">{it.label}</div>
                      <div className="text-[10px] leading-tight text-term-dim">{it.desc}</div>
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
