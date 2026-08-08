import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { createChart, ColorType, type IChartApi, type ISeriesApi } from "lightweight-charts";
import { api } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { fmtPrice } from "../lib/format";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { PanelMessage } from "../components/Panel";

export function StrategyPanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const [preset, setPreset] = useState("bull_call_spread");
  const elRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Line"> | null>(null);
  const zeroRef = useRef<ISeriesApi<"Line"> | null>(null);

  const presets = useQuery({ queryKey: ["strategyPresets"], queryFn: api.strategyPresets });
  const { data } = useQuery({
    queryKey: ["strategy", symbol, preset],
    queryFn: () => api.strategy(symbol, preset),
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
    if (!chart || !data || data.error) return;
    [seriesRef, zeroRef].forEach((ref) => { if (ref.current) { try { chart.removeSeries(ref.current); } catch {} ref.current = null; } });
    // payoff curve — encode price on the (numeric) time axis
    const pl = chart.addLineSeries({ color: "#f5a623", lineWidth: 2, lastValueVisible: false, priceLineVisible: false });
    pl.setData(data.curve.map((p) => ({ time: p.price as any, value: p.pl })));
    const zero = chart.addLineSeries({ color: "#6b7280", lineWidth: 1, lineStyle: 2, lastValueVisible: false, priceLineVisible: false });
    zero.setData(data.curve.map((p) => ({ time: p.price as any, value: 0 })));
    seriesRef.current = pl; zeroRef.current = zero;
    chart.timeScale().fitContent();
  }, [data]);

  return (
    <div className="flex h-full flex-col text-xs">
      <div className="flex items-center justify-between border-b border-term-border px-2 py-1">
        <div className="flex items-center gap-2">
          <span className="font-bold">{symbol}</span>
          <select value={preset} onChange={(e) => setPreset(e.target.value)}
            className="bg-term-head px-1 py-0.5 text-[10px] outline-none">
            {presets.data?.map((p) => <option key={p.key} value={p.key}>{p.name}</option>)}
          </select>
        </div>
        <FreshnessBadge f={data?.freshness} src="yfinance" />
      </div>

      {data?.error ? <PanelMessage>{data.error}</PanelMessage> : data ? (
        <>
          <div className="grid grid-cols-4 gap-1 border-b border-term-border px-2 py-1 text-center">
            <div><div className="text-[9px] text-term-dim">Net {data.net_premium >= 0 ? "Debit" : "Credit"}</div><div className="tnum font-bold">${fmtPrice(Math.abs(data.net_premium))}</div></div>
            <div><div className="text-[9px] text-term-dim">Max Profit</div><div className="tnum font-bold text-term-up">${fmtPrice(data.max_profit)}</div></div>
            <div><div className="text-[9px] text-term-dim">Max Loss</div><div className="tnum font-bold text-term-down">${fmtPrice(data.max_loss)}</div></div>
            <div><div className="text-[9px] text-term-dim">Breakeven</div><div className="tnum font-bold text-term-accent">{data.breakevens.map((b) => fmtPrice(b)).join(", ") || "—"}</div></div>
          </div>
          <div className="flex flex-wrap gap-x-3 px-2 py-0.5 text-[10px]">
            {data.legs.map((l, i) => (
              <span key={i} className={l.side === "long" ? "text-term-up" : "text-term-down"}>
                {l.side === "long" ? "+" : "−"}{l.type === "stock" ? "100sh" : `${l.type[0].toUpperCase()} ${fmtPrice(l.strike)}`}
                {l.type !== "stock" && <span className="text-term-dim"> @{fmtPrice(l.price ?? 0)}</span>}
              </span>
            ))}
            <span className="ml-auto text-term-dim">spot {fmtPrice(data.spot)} · {data.expiration}</span>
          </div>
          <div ref={elRef} className="min-h-0 flex-1" />
          <div className="border-t border-term-border px-2 py-0.5 text-[9px] text-term-dim">payoff at expiration · x = underlying price · per-share P/L</div>
        </>
      ) : <PanelMessage>Loading strategy…</PanelMessage>}
    </div>
  );
}
