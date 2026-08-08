import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { createChart, ColorType, type IChartApi, type ISeriesApi } from "lightweight-charts";
import { api } from "../lib/api";
import { useStore } from "../store/useStore";
import { fmtPct, deltaClass } from "../lib/format";
import { PanelMessage } from "../components/Panel";

const PALETTE = ["#f5a623", "#4da6ff", "#16c784", "#c084fc", "#ea3943", "#22d3ee", "#f472b6", "#a3e635"];
const LOOKBACKS = [30, 90, 180, 365];

export function ComparePanel() {
  const watchlist = useStore((s) => s.watchlist);
  const [lookback, setLookback] = useState(180);
  const [input, setInput] = useState("");
  const [symbols, setSymbols] = useState<string[]>(watchlist.slice(0, 4));
  const elRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Line">[]>([]);

  const { data } = useQuery({
    queryKey: ["compare", symbols, lookback],
    queryFn: () => api.compare(symbols, lookback),
    enabled: symbols.length >= 1,
  });

  useEffect(() => {
    if (!elRef.current || chartRef.current) return;
    const chart = createChart(elRef.current, {
      layout: { background: { type: ColorType.Solid, color: "#111318" }, textColor: "#6b7280" },
      grid: { vertLines: { color: "#1f2329" }, horzLines: { color: "#1f2329" } },
      rightPriceScale: { borderColor: "#1f2329" }, timeScale: { borderColor: "#1f2329", timeVisible: false },
      crosshair: { mode: 0 }, autoSize: true,
    });
    chartRef.current = chart;
    return () => { chart.remove(); chartRef.current = null; };
  }, []);

  useEffect(() => {
    const chart = chartRef.current;
    if (!chart || !data) return;
    seriesRef.current.forEach((s) => { try { chart.removeSeries(s); } catch {} });
    seriesRef.current = [];
    data.series.forEach((s, i) => {
      const line = chart.addLineSeries({ color: PALETTE[i % PALETTE.length], lineWidth: 2, lastValueVisible: true, priceLineVisible: false });
      line.setData(s.points.map((p) => ({ time: p.time as any, value: p.value })));
      seriesRef.current.push(line);
    });
    chart.timeScale().fitContent();
  }, [data]);

  const add = (s: string) => { const u = s.toUpperCase(); if (u && !symbols.includes(u)) setSymbols([...symbols, u].slice(0, 8)); };

  return (
    <div className="flex h-full flex-col">
      <div className="flex flex-wrap items-center gap-1 border-b border-term-border px-2 py-1">
        <input value={input} onChange={(e) => setInput(e.target.value.toUpperCase())}
          onKeyDown={(e) => { if (e.key === "Enter" && input) { add(input); setInput(""); } }}
          placeholder="+ symbol" className="w-20 bg-term-head px-2 py-0.5 text-xs outline-none placeholder:text-term-dim" />
        <div className="ml-auto flex gap-1">
          {LOOKBACKS.map((lb) => (
            <button key={lb} onClick={() => setLookback(lb)}
              className={`rounded px-1.5 py-0.5 text-[10px] ${lookback === lb ? "bg-term-accent text-black" : "text-term-dim hover:text-term-text"}`}>{lb >= 365 ? "1Y" : `${lb}d`}</button>
          ))}
        </div>
      </div>
      <div className="flex flex-wrap gap-x-3 gap-y-0.5 px-2 py-1 text-[11px]">
        {data?.series.map((s, i) => (
          <span key={s.symbol} className="flex items-center gap-1">
            <span className="inline-block h-2 w-2 rounded-full" style={{ background: PALETTE[i % PALETTE.length] }} />
            <span className="font-semibold">{s.symbol}</span>
            <span className={`tnum ${deltaClass(s.total_return_pct)}`}>{fmtPct(s.total_return_pct)}</span>
            <button onClick={() => setSymbols(symbols.filter((x) => x !== s.symbol))} className="text-term-dim hover:text-term-down">✕</button>
          </span>
        ))}
      </div>
      {symbols.length === 0 && <PanelMessage>Add symbols to compare relative performance.</PanelMessage>}
      <div ref={elRef} className="min-h-0 flex-1" />
    </div>
  );
}
