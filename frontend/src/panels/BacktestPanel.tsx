import { useEffect, useRef, useState } from "react";
import { createChart, ColorType, type IChartApi } from "lightweight-charts";
import { API_BASE } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { fmtNum, deltaClass } from "../lib/format";
import { PanelMessage } from "../components/Panel";

interface Result {
  symbol: string; final_equity: number; total_return_pct: number;
  buyhold_return_pct: number; cagr_pct: number; sharpe: number;
  max_drawdown_pct: number; trades: number; win_rate_pct: number;
  curve: { time: number; value: number; buyhold: number }[];
  error?: string;
}

function Stat({ label, value, cls }: { label: string; value: string; cls?: string }) {
  return (
    <div className="flex flex-col">
      <span className="text-[10px] text-term-dim">{label}</span>
      <span className={`tnum text-sm font-bold ${cls ?? ""}`}>{value}</span>
    </div>
  );
}

export function BacktestPanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const [fast, setFast] = useState("20");
  const [slow, setSlow] = useState("50");
  const [res, setRes] = useState<Result | null>(null);
  const [loading, setLoading] = useState(false);
  const elRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);

  const run = async () => {
    setLoading(true);
    try {
      const r = await fetch(`${API_BASE}/api/backtest/sma/${symbol}?fast=${fast}&slow=${slow}`);
      setRes(await r.json());
    } catch { setRes(null); }
    setLoading(false);
  };

  useEffect(() => {
    if (!elRef.current || chartRef.current) return;
    const chart = createChart(elRef.current, {
      layout: { background: { type: ColorType.Solid, color: "#111318" }, textColor: "#6b7280" },
      grid: { vertLines: { color: "#1f2329" }, horzLines: { color: "#1f2329" } },
      rightPriceScale: { borderColor: "#1f2329" }, timeScale: { borderColor: "#1f2329" },
      autoSize: true,
    });
    chartRef.current = chart;
    return () => { chart.remove(); chartRef.current = null; };
  }, []);

  useEffect(() => {
    const chart = chartRef.current;
    if (!chart || !res?.curve) return;
    const strat = chart.addLineSeries({ color: "#f5a623", lineWidth: 2, lastValueVisible: false });
    const bh = chart.addLineSeries({ color: "#4da6ff", lineWidth: 1, lastValueVisible: false });
    strat.setData(res.curve.map((p) => ({ time: p.time as any, value: p.value })));
    bh.setData(res.curve.map((p) => ({ time: p.time as any, value: p.buyhold })));
    chart.timeScale().fitContent();
    return () => { try { chart.removeSeries(strat); chart.removeSeries(bh); } catch {} };
  }, [res]);

  return (
    <div className="flex h-full flex-col text-xs">
      <div className="flex flex-wrap items-end gap-2 border-b border-term-border p-2">
        <span className="font-bold">{symbol}</span>
        <span className="text-term-dim">SMA cross</span>
        <label className="flex flex-col"><span className="text-[10px] text-term-dim">Fast</span>
          <input value={fast} onChange={(e) => setFast(e.target.value)} className="w-14 bg-term-head px-2 py-1 outline-none" /></label>
        <label className="flex flex-col"><span className="text-[10px] text-term-dim">Slow</span>
          <input value={slow} onChange={(e) => setSlow(e.target.value)} className="w-14 bg-term-head px-2 py-1 outline-none" /></label>
        <button onClick={run} disabled={loading} className="rounded bg-term-accent/20 px-3 py-1 text-term-accent hover:bg-term-accent/30">
          {loading ? "…" : "Run"}
        </button>
        <span className="ml-auto text-[10px] text-term-accent">strategy</span>
        <span className="text-[10px] text-blue-300">buy &amp; hold</span>
      </div>
      {res?.error && <PanelMessage>{res.error}</PanelMessage>}
      {res && !res.error && (
        <div className="grid grid-cols-4 gap-2 border-b border-term-border p-2">
          <Stat label="Strategy" value={`${res.total_return_pct}%`} cls={deltaClass(res.total_return_pct)} />
          <Stat label="Buy&Hold" value={`${res.buyhold_return_pct}%`} cls={deltaClass(res.buyhold_return_pct)} />
          <Stat label="CAGR" value={`${res.cagr_pct}%`} />
          <Stat label="Sharpe" value={fmtNum(res.sharpe, 2)} />
          <Stat label="Max DD" value={`-${res.max_drawdown_pct}%`} cls="text-term-down" />
          <Stat label="Trades" value={String(res.trades)} />
          <Stat label="Win rate" value={`${res.win_rate_pct}%`} />
          <Stat label="Final" value={`$${fmtNum(res.final_equity, 0)}`} />
        </div>
      )}
      <div ref={elRef} className="min-h-0 flex-1">
        {!res && !loading && <PanelMessage>Set periods and Run to backtest an SMA crossover on {symbol}.</PanelMessage>}
      </div>
    </div>
  );
}
