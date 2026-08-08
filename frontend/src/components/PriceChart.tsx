import { useEffect, useRef, useState } from "react";
import { createChart, ColorType, type IChartApi, type ISeriesApi } from "lightweight-charts";
import type { Bar, Freshness } from "../lib/api";
import { sma, ema, rsi, bollinger } from "../lib/indicators";
import { FreshnessBadge } from "./FreshnessBadge";

type Ind = "SMA20" | "SMA50" | "EMA20" | "BOLL" | "RSI";
const IND_LIST: Ind[] = ["SMA20", "SMA50", "EMA20", "BOLL", "RSI"];

export function PriceChart({
  bars, symbol, freshness, source, interval, intervals, onInterval, symbolControl, livePrice,
}: {
  bars: Bar[] | undefined;
  symbol: string;
  freshness?: Freshness;
  source?: string;
  interval: string;
  intervals: string[];
  onInterval: (i: string) => void;
  symbolControl?: React.ReactNode;  // optional inline ticker editor
  livePrice?: number | null;        // live price → updates the last candle
}) {
  const elRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const volRef = useRef<ISeriesApi<"Histogram"> | null>(null);
  const overlayRef = useRef<ISeriesApi<"Line">[]>([]);
  const rsiRef = useRef<ISeriesApi<"Line"> | null>(null);
  const lastBarRef = useRef<Bar | null>(null);   // last candle, for live updates
  const [active, setActive] = useState<Set<Ind>>(new Set(["SMA20", "SMA50"]));

  useEffect(() => {
    if (!elRef.current) return;
    const chart = createChart(elRef.current, {
      layout: { background: { type: ColorType.Solid, color: "#111318" }, textColor: "#6b7280" },
      grid: { vertLines: { color: "#1f2329" }, horzLines: { color: "#1f2329" } },
      timeScale: { borderColor: "#1f2329", timeVisible: true },
      rightPriceScale: { borderColor: "#1f2329" },
      crosshair: { mode: 0 },
      autoSize: true,
    });
    const candle = chart.addCandlestickSeries({
      upColor: "#16c784", downColor: "#ea3943", borderUpColor: "#16c784",
      borderDownColor: "#ea3943", wickUpColor: "#16c784", wickDownColor: "#ea3943",
    });
    const vol = chart.addHistogramSeries({ priceFormat: { type: "volume" }, priceScaleId: "", color: "#2a2f37" });
    vol.priceScale().applyOptions({ scaleMargins: { top: 0.85, bottom: 0 } });
    chartRef.current = chart; candleRef.current = candle; volRef.current = vol;
    return () => { chart.remove(); chartRef.current = null; };
  }, []);

  useEffect(() => {
    const chart = chartRef.current;
    if (!chart || !candleRef.current || !bars) return;
    candleRef.current.setData(bars.map((b) => ({ time: b.time as any, open: b.open, high: b.high, low: b.low, close: b.close })));
    volRef.current?.setData(bars.map((b) => ({ time: b.time as any, value: b.volume ?? 0, color: b.close >= b.open ? "#16c78433" : "#ea394333" })));
    lastBarRef.current = bars.length ? { ...bars[bars.length - 1] } : null;

    // clear old overlays
    overlayRef.current.forEach((s) => { try { chart.removeSeries(s); } catch {} });
    overlayRef.current = [];
    if (rsiRef.current) { try { chart.removeSeries(rsiRef.current); } catch {} rsiRef.current = null; }

    const addLine = (data: { time: number; value: number }[], color: string) => {
      const s = chart.addLineSeries({ color, lineWidth: 1, priceLineVisible: false, lastValueVisible: false });
      s.setData(data.map((p) => ({ time: p.time as any, value: p.value })));
      overlayRef.current.push(s);
    };
    if (active.has("SMA20")) addLine(sma(bars, 20), "#f5a623");
    if (active.has("SMA50")) addLine(sma(bars, 50), "#4da6ff");
    if (active.has("EMA20")) addLine(ema(bars, 20), "#c084fc");
    if (active.has("BOLL")) { const b = bollinger(bars, 20, 2); addLine(b.upper, "#6b7280"); addLine(b.lower, "#6b7280"); }
    if (active.has("RSI")) {
      const s = chart.addLineSeries({ color: "#16c784", lineWidth: 1, priceScaleId: "rsi", lastValueVisible: false });
      s.priceScale().applyOptions({ scaleMargins: { top: 0.0, bottom: 0.0 } });
      s.setData(rsi(bars, 14).map((p) => ({ time: p.time as any, value: p.value })));
      rsiRef.current = s;
    }
    chart.timeScale().fitContent();
  }, [bars, active]);

  // Live tick: update the last candle's close (and extend high/low) in real time
  // so every chart shows a moving price between full refetches.
  useEffect(() => {
    const last = lastBarRef.current;
    if (!candleRef.current || !last || livePrice == null) return;
    const close = livePrice;
    const high = Math.max(last.high, close);
    const low = Math.min(last.low, close);
    last.close = close; last.high = high; last.low = low;
    candleRef.current.update({ time: last.time as any, open: last.open, high, low, close });
  }, [livePrice]);

  const toggle = (i: Ind) => setActive((prev) => {
    const n = new Set(prev); n.has(i) ? n.delete(i) : n.add(i); return n;
  });

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-term-border px-2 py-1">
        <div className="flex items-center gap-2">
          {symbolControl ?? <span className="text-sm font-bold">{symbol}</span>}
          <FreshnessBadge f={freshness} src={source} />
        </div>
        <div className="flex items-center gap-1">
          {IND_LIST.map((i) => (
            <button key={i} onClick={() => toggle(i)}
              className={`rounded px-1 py-0.5 text-[9px] ${active.has(i) ? "bg-term-border text-term-text" : "text-term-dim hover:text-term-text"}`}>{i}</button>
          ))}
          <span className="mx-1 text-term-border">|</span>
          {intervals.map((iv) => (
            <button key={iv} onClick={() => onInterval(iv)}
              className={`rounded px-1.5 py-0.5 text-[10px] ${interval === iv ? "bg-term-accent text-black" : "text-term-dim hover:text-term-text"}`}>{iv}</button>
          ))}
        </div>
      </div>
      <div ref={elRef} className="min-h-0 flex-1" />
    </div>
  );
}
