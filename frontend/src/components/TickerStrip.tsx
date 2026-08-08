import { useState, useRef, useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, type Quote } from "../lib/api";
import { useStore } from "../store/useStore";
import { fmtPrice, fmtPct, deltaClass } from "../lib/format";
import { SymbolInput } from "./SymbolInput";

const isCrypto = (s: string) => s.includes("-") || s.endsWith("USD") && s.length > 5;

function Item({ q, onClick }: { q: Quote; onClick: () => void }) {
  const label = q.symbol.replace("-USD", "");
  return (
    <button onClick={onClick} className="flex shrink-0 items-baseline gap-1.5 px-3 hover:bg-term-head">
      <span className="font-semibold text-term-text">{label}</span>
      <span className="tnum text-term-dim">{fmtPrice(q.price)}</span>
      <span className={`tnum text-[11px] ${deltaClass(q.change_pct)}`}>{fmtPct(q.change_pct)}</span>
    </button>
  );
}

export function TickerStrip() {
  const symbols = useStore((s) => s.tickerStrip);
  const addTickerSymbol = useStore((s) => s.addTickerSymbol);
  const removeTickerSymbol = useStore((s) => s.removeTickerSymbol);
  const setActiveSymbol = useStore((s) => s.setActiveSymbol);
  const setActiveCrypto = useStore((s) => s.setActiveCrypto);
  const [cfg, setCfg] = useState(false);

  const eq = symbols.filter((s) => !isCrypto(s));
  const cx = symbols.filter(isCrypto);

  const { data: eqQ } = useQuery({
    queryKey: ["stripEq", eq], queryFn: () => api.eqQuotes(eq), refetchInterval: 10000, enabled: eq.length > 0,
  });
  const { data: cxQ } = useQuery({
    queryKey: ["stripCx", cx],
    queryFn: async () => (await Promise.all(cx.map((s) => api.cxQuote(s).catch(() => null)))).filter(Boolean) as Quote[],
    refetchInterval: 6000, enabled: cx.length > 0,
  });

  // keep original order
  const bySym = new Map<string, Quote>();
  [...(eqQ ?? []), ...(cxQ ?? [])].forEach((q) => bySym.set(q.symbol, q));
  const quotes = symbols.map((s) => bySym.get(s)).filter(Boolean) as Quote[];

  const onClick = (q: Quote) => (isCrypto(q.symbol) ? setActiveCrypto(q.symbol) : setActiveSymbol(q.symbol));
  // distinct key prefix per copy so the duplicated marquee track reconciles
  // correctly (duplicate React keys silently break the seamless loop).
  const makeRow = (prefix: string) =>
    quotes.map((q) => <Item key={`${prefix}-${q.symbol}`} q={q} onClick={() => onClick(q)} />);
  const row = makeRow("m");

  // Only roll when the content overflows; otherwise keep it static. When it
  // does roll, animate exactly one copy-width for a seamless gap-free loop.
  const trackRef = useRef<HTMLDivElement>(null);
  const measureRef = useRef<HTMLDivElement>(null);
  const [overflow, setOverflow] = useState(false);
  const [dur, setDur] = useState(60);
  useEffect(() => {
    const measure = () => {
      const cw = trackRef.current?.clientWidth ?? 0;
      const sw = measureRef.current?.scrollWidth ?? 0;
      setOverflow(sw > cw + 4);
      setDur(Math.max(20, sw / 40)); // steady ~40px/s
    };
    measure();
    const ro = new ResizeObserver(measure);
    if (trackRef.current) ro.observe(trackRef.current);
    return () => ro.disconnect();
  }, [quotes.length]);

  return (
    <div className="relative flex items-center border-b border-term-border bg-term-bg text-xs">
      <div ref={trackRef} className="ticker-track flex-1 overflow-hidden py-1">
        {/* hidden single copy used only to measure natural width (must be flex
            + nowrap so items lay out in a row, like the real track) */}
        <div ref={measureRef} className="pointer-events-none absolute flex h-0 w-max flex-nowrap overflow-hidden whitespace-nowrap opacity-0">{row}</div>
        {quotes.length > 0 && (
          overflow ? (
            <div className="ticker-roll flex w-max whitespace-nowrap" style={{ animationDuration: `${dur}s` }}>
              <div className="flex">{makeRow("a")}</div>
              <div className="flex" aria-hidden>{makeRow("b")}</div>
            </div>
          ) : (
            <div className="flex whitespace-nowrap">{makeRow("s")}</div>
          )
        )}
      </div>
      {/* config button */}
      <button onClick={() => setCfg((v) => !v)}
        className="shrink-0 border-l border-term-border px-2 py-1 text-term-dim hover:text-term-accent" title="Configure ticker strip">
        ⚙
      </button>
      {cfg && (
        <div className="absolute right-0 top-full z-50 mt-0.5 w-60 rounded border border-term-border bg-term-panel p-2 shadow-2xl">
          <div className="mb-1 flex items-center gap-1">
            <span className="text-[10px] text-term-dim">add</span>
            <SymbolInput value="" onChange={(s) => addTickerSymbol(s)} width="w-full" clearOnSelect placeholder="ticker or crypto…" />
          </div>
          <div className="max-h-48 overflow-auto">
            {symbols.map((s) => (
              <div key={s} className="flex items-center justify-between px-1 py-0.5 text-xs hover:bg-term-head">
                <span>{s.replace("-USD", "")}</span>
                <button onClick={() => removeTickerSymbol(s)} className="text-term-dim hover:text-term-down">✕</button>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
