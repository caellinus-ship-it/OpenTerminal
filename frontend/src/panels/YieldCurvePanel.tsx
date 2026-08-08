import { useEffect, useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import { createChart, ColorType, type IChartApi } from "lightweight-charts";
import { api } from "../lib/api";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { PanelMessage } from "../components/Panel";

const TENOR_ORDER = ["1M","3M","6M","1Y","2Y","3Y","5Y","7Y","10Y","20Y","30Y"];

export function YieldCurvePanel() {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);

  const { data, error } = useQuery({
    queryKey: ["yieldCurve"],
    queryFn: api.yieldCurve,
    refetchInterval: 3600_000,
    retry: false,
  });

  useEffect(() => {
    if (!containerRef.current || chartRef.current) return;
    const chart = createChart(containerRef.current, {
      layout: { background: { type: ColorType.Solid, color: "#111318" }, textColor: "#6b7280" },
      grid: { vertLines: { color: "#1f2329" }, horzLines: { color: "#1f2329" } },
      rightPriceScale: { borderColor: "#1f2329" },
      timeScale: { borderColor: "#1f2329" },
      autoSize: true,
    });
    chartRef.current = chart;
    return () => { chart.remove(); chartRef.current = null; };
  }, []);

  useEffect(() => {
    if (!chartRef.current || !data) return;
    const sorted = [...data.curve].sort((a, b) => TENOR_ORDER.indexOf(a.tenor) - TENOR_ORDER.indexOf(b.tenor));
    const series = chartRef.current.addAreaSeries({
      lineColor: "#f5a623", topColor: "#f5a62333", bottomColor: "#f5a62300", lineWidth: 2,
    });
    // map tenor index -> synthetic time so x-axis is ordered by maturity
    series.setData(sorted.map((p, i) => ({ time: (i + 1) as any, value: p.yield })));
    chartRef.current.timeScale().fitContent();
    return () => { try { chartRef.current?.removeSeries(series); } catch {} };
  }, [data]);

  if (error) {
    return <PanelMessage>FRED key not configured — add <code className="mx-1 text-term-accent">FRED_API_KEY</code> to .env to enable the yield curve (free at fred.stlouisfed.org).</PanelMessage>;
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-term-border px-2 py-1">
        <span className="text-[11px] text-term-dim">{data ? `${data.curve.length} tenors` : "loading…"}</span>
        <FreshnessBadge f="EOD" src="FRED" />
      </div>
      <div className="flex gap-2 overflow-x-auto px-2 py-1 text-[10px]">
        {data?.curve.map((p) => (
          <div key={p.tenor} className="text-center">
            <div className="text-term-dim">{p.tenor}</div>
            <div className="tnum text-term-accent">{p.yield.toFixed(2)}</div>
          </div>
        ))}
      </div>
      <div ref={containerRef} className="min-h-0 flex-1" />
    </div>
  );
}
