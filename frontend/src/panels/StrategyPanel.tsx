import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { createChart, ColorType, type IChartApi, type ISeriesApi } from "lightweight-charts";
import { api, type CustomLegInput, type Strategy } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { fmtPrice } from "../lib/format";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { PanelMessage } from "../components/Panel";

function PayoffChart({ data }: { data: Strategy }) {
  const elRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Line"> | null>(null);
  const zeroRef = useRef<ISeriesApi<"Line"> | null>(null);

  useEffect(() => {
    if (!elRef.current || chartRef.current) return;
    const chart = createChart(elRef.current, {
      layout: { background: { type: ColorType.Solid, color: "#111318" }, textColor: "#6b7280" },
      grid: { vertLines: { color: "#1f2329" }, horzLines: { color: "#1f2329" } },
      rightPriceScale: { borderColor: "#1f2329" },
      timeScale: { borderColor: "#1f2329", timeVisible: false },
      crosshair: { mode: 0 }, autoSize: true,
    });
    chartRef.current = chart;
    return () => { chart.remove(); chartRef.current = null; };
  }, []);

  useEffect(() => {
    const chart = chartRef.current;
    if (!chart || !data || data.error) return;
    [seriesRef, zeroRef].forEach((ref) => {
      if (ref.current) { try { chart.removeSeries(ref.current); } catch { /* */ } ref.current = null; }
    });
    // payoff curve — encode price on the (numeric) time axis
    const pl = chart.addLineSeries({ color: "#f5a623", lineWidth: 2, lastValueVisible: false, priceLineVisible: false });
    pl.setData(data.curve.map((p) => ({ time: p.price as any, value: p.pl })));
    const zero = chart.addLineSeries({ color: "#6b7280", lineWidth: 1, lineStyle: 2, lastValueVisible: false, priceLineVisible: false });
    zero.setData(data.curve.map((p) => ({ time: p.price as any, value: 0 })));
    seriesRef.current = pl; zeroRef.current = zero;
    chart.timeScale().fitContent();
  }, [data]);

  return <div ref={elRef} className="min-h-0 flex-1" />;
}

export function StrategyPanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const [preset, setPreset] = useState("bull_call_spread");
  const [custom, setCustom] = useState(false);
  const [legs, setLegs] = useState<CustomLegInput[]>([]);

  const presets = useQuery({ queryKey: ["strategyPresets"], queryFn: api.strategyPresets });
  const chain = useQuery({
    queryKey: ["strategyStrikes", symbol],
    queryFn: () => api.strategyStrikes(symbol),
    staleTime: 120000, enabled: custom,
  });

  const presetQ = useQuery({
    queryKey: ["strategy", symbol, preset],
    queryFn: () => api.strategy(symbol, preset),
    enabled: !custom,
  });
  const customQ = useQuery({
    queryKey: ["strategyCustom", symbol, legs],
    queryFn: () => api.strategyCustom(symbol, legs),
    enabled: custom && legs.length > 0,
  });
  const data = custom ? customQ.data : presetQ.data;

  const strikeOpts = useMemo(() => {
    const c = chain.data;
    if (!c) return { call: [] as number[], put: [] as number[] };
    return { call: c.calls.map((r) => r.strike), put: c.puts.map((r) => r.strike) };
  }, [chain.data]);

  const setLeg = (i: number, patch: Partial<CustomLegInput>) =>
    setLegs((ls) => ls.map((l, j) => (j === i ? { ...l, ...patch } : l)));

  const addLeg = () => {
    const spot = chain.data?.spot ?? 0;
    const near = strikeOpts.call.reduce<number | undefined>(
      (best, s) => (best === undefined || Math.abs(s - spot) < Math.abs(best - spot) ? s : best),
      undefined);
    setLegs((ls) => [...ls, { type: "call", side: "long", qty: 1, strike: near }]);
  };

  const toggleCustom = () => {
    // seed the editor from the current preset's legs so switching over starts
    // from something real rather than an empty canvas
    if (!custom) {
      const seed = (presetQ.data?.legs ?? [])
        .filter((l) => l.type !== "stock")
        .map((l) => ({ type: l.type as "call" | "put", side: l.side as "long" | "short",
                       strike: l.strike, qty: l.qty || 1 }));
      setLegs(seed);
    }
    setCustom((v) => !v);
  };

  return (
    <div className="flex h-full flex-col text-xs">
      <div className="flex items-center justify-between border-b border-term-border px-2 py-1">
        <div className="flex items-center gap-2">
          <span className="font-bold">{symbol}</span>
          {custom ? (
            <span className="text-[10px] text-term-accent">
              Custom · {legs.length} leg{legs.length === 1 ? "" : "s"}
            </span>
          ) : (
            <select value={preset} onChange={(e) => setPreset(e.target.value)}
              className="no-drag bg-term-head px-1 py-0.5 text-[10px] outline-none">
              {presets.data?.map((p) => <option key={p.key} value={p.key}>{p.name}</option>)}
            </select>
          )}
          <button onClick={toggleCustom}
            className={`no-drag rounded px-1.5 py-0.5 text-[10px] ${custom
              ? "bg-term-accent/20 text-term-accent"
              : "border border-term-border/60 text-term-dim hover:text-term-text"}`}>
            {custom ? "← Presets" : "Custom"}
          </button>
        </div>
        <FreshnessBadge f={data?.freshness} src="yfinance" />
      </div>

      {custom && (
        <div className="no-drag max-h-32 overflow-auto border-b border-term-border px-2 py-1">
          {legs.map((l, i) => (
            <div key={i} className="mb-0.5 flex items-center gap-1 text-[10px]">
              <button onClick={() => setLeg(i, { side: l.side === "long" ? "short" : "long" })}
                className={`w-12 shrink-0 rounded px-1 py-0.5 font-bold ${l.side === "long"
                  ? "bg-term-up/20 text-term-up" : "bg-term-down/20 text-term-down"}`}>
                {l.side === "long" ? "LONG" : "SHORT"}
              </button>
              <select value={l.type} onChange={(e) => setLeg(i, { type: e.target.value as any })}
                className="shrink-0 bg-term-head px-1 py-0.5 outline-none">
                <option value="call">Call</option>
                <option value="put">Put</option>
                <option value="stock">Stock</option>
              </select>
              {l.type === "stock" ? (
                <span className="flex-1 truncate text-term-dim">@ spot {fmtPrice(chain.data?.spot ?? null)}</span>
              ) : (
                <select value={l.strike ?? ""} onChange={(e) => setLeg(i, { strike: Number(e.target.value) })}
                  className="min-w-0 flex-1 bg-term-head px-1 py-0.5 outline-none">
                  {(l.type === "call" ? strikeOpts.call : strikeOpts.put).map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              )}
              <input type="number" min={1} max={100} value={l.qty}
                onChange={(e) => setLeg(i, { qty: Math.max(1, Number(e.target.value) || 1) })}
                className="w-10 shrink-0 bg-term-head px-1 py-0.5 text-right outline-none" />
              <button onClick={() => setLegs((ls) => ls.filter((_, j) => j !== i))}
                className="shrink-0 px-1 text-term-dim hover:text-term-down" title="remove leg">✕</button>
            </div>
          ))}
          <div className="flex items-center gap-2">
            <button onClick={addLeg} disabled={!chain.data || legs.length >= 8}
              className="rounded bg-term-accent/20 px-2 py-0.5 text-[10px] text-term-accent disabled:opacity-40">
              ＋ Add leg
            </button>
            {legs.length > 0 && (
              <button onClick={() => setLegs([])}
                className="text-[10px] text-term-dim hover:text-term-text">clear</button>
            )}
            {custom && !chain.data && <span className="text-[10px] text-term-dim">loading chain…</span>}
          </div>
        </div>
      )}

      {custom && legs.length === 0 ? (
        <PanelMessage>Add legs to build a payoff.</PanelMessage>
      ) : data?.error ? (
        <PanelMessage>{data.error}</PanelMessage>
      ) : data ? (
        <>
          <div className="grid grid-cols-4 gap-1 border-b border-term-border px-2 py-1 text-center">
            <div>
              <div className="text-[9px] text-term-dim">Net {data.net_premium >= 0 ? "Debit" : "Credit"}</div>
              <div className="tnum font-bold">${fmtPrice(Math.abs(data.net_premium))}</div>
            </div>
            <div>
              <div className="text-[9px] text-term-dim">Max Profit</div>
              <div className="tnum font-bold text-term-up">
                {data.max_profit_unbounded ? "unlimited" : `$${fmtPrice(data.max_profit)}`}
              </div>
            </div>
            <div>
              <div className="text-[9px] text-term-dim">Max Loss</div>
              <div className="tnum font-bold text-term-down">
                {data.max_loss_unbounded ? "unlimited" : `$${fmtPrice(data.max_loss)}`}
              </div>
            </div>
            <div>
              <div className="text-[9px] text-term-dim">Breakeven</div>
              <div className="tnum font-bold text-term-accent">
                {data.breakevens.map((b) => fmtPrice(b)).join(", ") || "—"}
              </div>
            </div>
          </div>
          <div className="flex flex-wrap gap-x-3 px-2 py-0.5 text-[10px]">
            {data.legs.map((l, i) => (
              <span key={i} className={l.side === "long" ? "text-term-up" : "text-term-down"}>
                {l.side === "long" ? "+" : "−"}{l.qty > 1 ? `${l.qty}×` : ""}
                {l.type === "stock" ? "stock" : `${l.type[0].toUpperCase()} ${fmtPrice(l.strike)}`}
                {l.type !== "stock" && <span className="text-term-dim"> @{fmtPrice(l.price ?? 0)}</span>}
              </span>
            ))}
            <span className="ml-auto text-term-dim">spot {fmtPrice(data.spot)} · {data.expiration}</span>
          </div>
          <PayoffChart data={data} />
          <div className="border-t border-term-border px-2 py-0.5 text-[9px] text-term-dim">
            payoff at expiration · x = underlying price · per-share P/L
            {(data.max_profit_unbounded || data.max_loss_unbounded) &&
              " · “unlimited” = P/L still rising at the edge of the sampled range, not a real bound"}
          </div>
        </>
      ) : <PanelMessage>Loading strategy…</PanelMessage>}
    </div>
  );
}
