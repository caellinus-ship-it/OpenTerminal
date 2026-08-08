import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { usePanelSymbol, usePanelCrypto } from "../store/useStore";
import { openTapeStream, openOrderBookStream, type Trade, type BookSnapshot } from "../lib/ws";
import { fmtPrice, fmtPct } from "../lib/format";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { SymbolInput } from "../components/SymbolInput";
import { PanelMessage } from "../components/Panel";

const sz = (v: number | null) => v == null ? "—" : v.toLocaleString("en-US", { maximumFractionDigits: 4 });
const fmtTime = (iso: string) => { try { return new Date(iso).toLocaleTimeString("en-US", { hour12: false }); } catch { return ""; } };

export function OrderBookPanel({ panelId }: { panelId?: string }) {
  const [asset, setAsset] = useState<"crypto" | "equity">("crypto");
  const [view, setView] = useState<"flow" | "depth" | "mixed">("depth");
  const eq = usePanelSymbol(panelId);
  const cx = usePanelCrypto(panelId);
  const [symbol, setSymbol] = asset === "crypto" ? cx : eq;

  // live order flow (executed buys/sells as they happen) for the current symbol
  const [flow, setFlow] = useState<Trade[]>([]);
  const bufRef = useRef<Trade[]>([]);
  useEffect(() => {
    bufRef.current = []; setFlow([]);
    const crypto = asset === "crypto" ? [symbol] : [];
    const equity = asset === "equity" ? [symbol] : [];
    const stop = openTapeStream(crypto, equity, (t) => {
      bufRef.current = [t, ...bufRef.current].slice(0, 100);
    });
    const iv = setInterval(() => setFlow([...bufRef.current]), 250);
    return () => { stop(); clearInterval(iv); };
  }, [asset, symbol]);

  // LIVE streaming crypto order book (Coinbase level2 — continuous updates)
  const [liveBook, setLiveBook] = useState<BookSnapshot | null>(null);
  useEffect(() => {
    setLiveBook(null);
    if (asset !== "crypto") return;
    const stop = openOrderBookStream(symbol, setLiveBook);
    return stop;
  }, [asset, symbol]);

  const stockBook = useQuery({
    queryKey: ["eqBook", symbol], queryFn: () => api.eqOrderbook(symbol),
    refetchInterval: 4000, enabled: asset === "equity",
  });

  const onChange = asset === "crypto"
    ? (s: string) => { const u = s.toUpperCase().replace("/", "-"); setSymbol(u.includes("-") ? u : `${u}-USD`); }
    : setSymbol;

  const header = (
    <div className="flex items-center justify-between gap-2 border-b border-term-border px-2 py-1">
      <div className="flex items-center gap-1">
        <div className="flex overflow-hidden rounded border border-term-border text-[10px]">
          {(["crypto", "equity"] as const).map((a) => (
            <button key={a} onClick={() => setAsset(a)}
              className={`px-2 py-0.5 ${asset === a ? "bg-term-accent text-black" : "text-term-dim"}`}>{a === "crypto" ? "Crypto" : "Stock"}</button>
          ))}
        </div>
        <SymbolInput value={symbol} onChange={onChange} asset={asset} width="w-24" />
      </div>
      <div className="flex items-center gap-2">
        <div className="flex items-center gap-0.5 rounded-full border border-term-border px-0.5 py-0.5 text-[9px] text-term-dim">
          {(["depth", "mixed", "flow"] as const).map((v) => (
            <button key={v} onClick={() => setView(v)}
              className={view === v ? "rounded-full bg-term-accent px-1.5 text-black" : "px-1.5 hover:text-term-text"}
              title={v === "depth" ? "Depth: bids/asks split" : v === "mixed" ? "Integrated: bids+asks merged by size" : "Flow: orders as they happen"}>
              {v === "depth" ? "Split" : v === "mixed" ? "Integrated" : "Flow"}
            </button>
          ))}
        </div>
        <FreshnessBadge f={asset === "crypto" ? "LIVE" : "IEX-only (~2-5% vol)"} src={asset === "crypto" ? "coinbase" : "alpaca"} />
      </div>
    </div>
  );

  const d = liveBook;
  const b = stockBook.data;

  // ─── FLOW: live orders/trades in the sequence they happened (newest first) ───
  if (view === "flow") {
    const maxFlow = Math.max(...flow.map((t) => (t.price ?? 0) * (t.size ?? 0)), 1e-9);
    return (
      <div className="flex h-full flex-col text-[11px]">
        {header}
        <div className="flex items-center justify-between border-b border-term-border bg-term-head px-2 py-0.5 text-[9px] text-term-dim">
          <span>time</span><span>side · price</span><span>size</span>
        </div>
        <div className="min-h-0 flex-1 overflow-auto">
          {flow.length === 0 && <PanelMessage>Waiting for orders…</PanelMessage>}
          {flow.map((t, i) => {
            const notional = (t.price ?? 0) * (t.size ?? 0);
            const big = notional >= maxFlow * 0.5;
            const text = t.side === "buy" ? "text-term-up" : "text-term-down";
            const bar = t.side === "buy" ? "#16c784" : "#ea3943";
            return (
              <div key={i} className="relative flex items-center justify-between px-2 leading-none" style={{ height: 18 }}>
                <div className="absolute inset-y-0 left-0" style={{ width: `${(notional / maxFlow) * 100}%`, background: bar, opacity: big ? 0.32 : 0.12 }} />
                <span className="relative text-[9px] text-term-dim">{fmtTime(t.time)}</span>
                <span className="relative flex items-center gap-1">
                  <span className={`font-bold ${text}`}>{t.side === "buy" ? "B" : "S"}</span>
                  <span className={`tnum ${text} ${big ? "font-bold" : ""}`}>{fmtPrice(t.price)}</span>
                </span>
                <span className={`relative tnum ${big ? `${text} font-bold` : "text-term-dim"}`}>{sz(t.size)}</span>
              </div>
            );
          })}
        </div>
      </div>
    );
  }

  // ─── DEPTH: order book snapshot (crypto ladder / equity top-of-book) ───
  const DepthRow = ({ p, s, side, max }: { p: number; s: number; side: "buy" | "sell"; max: number }) => {
    const big = s >= max * 0.6;
    const text = side === "buy" ? "text-term-up" : "text-term-down";
    const bar = side === "buy" ? "#16c784" : "#ea3943";
    return (
      <div className="relative flex items-center justify-between px-2 leading-none" style={{ height: 18 }}>
        <div className="absolute inset-y-0 right-0" style={{ width: `${(s / max) * 100}%`, background: bar, opacity: big ? 0.34 : 0.13 }} />
        <span className="relative flex items-center gap-1">
          <span className={text}>{side === "buy" ? "B" : "S"}</span>
          <span className={`tnum ${text} ${big ? "font-bold" : ""}`}>{fmtPrice(p)}</span>
        </span>
        <span className={`relative tnum ${big ? `${text} font-bold` : "text-term-dim"}`}>{sz(s)}</span>
      </div>
    );
  };

  if (asset === "equity") {
    return (
      <div className="flex h-full flex-col text-xs">
        {header}
        {stockBook.isLoading ? <PanelMessage>Loading…</PanelMessage> : !b || b.error || (b.bid == null && b.ask == null) ? (
          <PanelMessage>No quote for {symbol}. (IEX top-of-book; may be empty after hours.)</PanelMessage>
        ) : (
          <div className="flex flex-1 flex-col justify-center gap-2 p-3">
            <div className="flex items-center justify-between rounded bg-term-up/10 px-3 py-2">
              <span className="text-term-dim">BID</span>
              <span className="tnum text-lg font-bold text-term-up">{fmtPrice(b.bid)}</span>
              <span className="tnum text-term-dim">× {sz(b.bid_size)}</span>
            </div>
            <div className="flex items-center justify-between rounded bg-term-down/10 px-3 py-2">
              <span className="text-term-dim">ASK</span>
              <span className="tnum text-lg font-bold text-term-down">{fmtPrice(b.ask)}</span>
              <span className="tnum text-term-dim">× {sz(b.ask_size)}</span>
            </div>
            <div className="flex justify-between px-1 text-[10px] text-term-dim">
              <span>spread {fmtPrice(b.spread)}</span><span>{fmtPct(b.spread_pct)}</span>
            </div>
            <div className="text-center text-[9px] text-term-dim">IEX top-of-book · switch to Flow for live prints</div>
          </div>
        )}
      </div>
    );
  }

  const asks = (d?.asks ?? []).slice(0, 30);
  const bids = (d?.bids ?? []).slice(0, 30);
  const maxSize = Math.max(...asks.map(([, s]) => s), ...bids.map(([, s]) => s), 1e-9);

  // INTEGRATED ("as they happen"): live order-book changes in chronological
  // order (newest first), buys green / sells red interleaved.
  const changes = d?.changes ?? [];
  const maxChg = Math.max(...changes.map((c) => c.size), 1e-9);

  return (
    <div className="flex h-full flex-col text-[11px]">
      {header}
      <div className="flex items-center justify-between border-b border-term-border bg-term-head px-2 py-1">
        <span className="tnum font-bold"><span className="text-term-up">{fmtPrice(d?.best_bid)}</span> · <span className="text-term-down">{fmtPrice(d?.best_ask)}</span></span>
        <span className="text-[9px] text-term-dim">spread {fmtPct(d?.spread_pct)}</span>
      </div>
      {!d ? <PanelMessage>Connecting to live book…</PanelMessage> : view === "mixed" ? (
        changes.length === 0 ? <PanelMessage>Waiting for live order activity…</PanelMessage> : (
          <div className="min-h-0 flex-1 overflow-auto">
            {changes.map((c, i) => {
              const text = c.side === "buy" ? "text-term-up" : "text-term-down";
              const bar = c.side === "buy" ? "#16c784" : "#ea3943";
              const big = c.size >= maxChg * 0.5;
              return (
                <div key={i} className="relative flex items-center justify-between px-2 leading-none" style={{ height: 18 }}>
                  <div className="absolute inset-y-0 left-0" style={{ width: `${(c.size / maxChg) * 100}%`, background: bar, opacity: big ? 0.3 : 0.1 }} />
                  <span className="relative flex items-center gap-1">
                    <span className={`font-bold ${text}`}>{c.side === "buy" ? "B" : "S"}</span>
                    <span className="text-[8px] text-term-dim">{c.action === "pull" ? "✕" : "+"}</span>
                    <span className={`tnum ${text} ${big ? "font-bold" : ""}`}>{fmtPrice(c.price)}</span>
                  </span>
                  <span className={`relative tnum ${big ? `${text} font-bold` : "text-term-dim"}`}>{c.action === "pull" ? "—" : sz(c.size)}</span>
                </div>
              );
            })}
          </div>
        )
      ) : (
        <div className="min-h-0 flex-1 overflow-auto">
          {asks.slice().reverse().map(([p, s], i) => <DepthRow key={`a${i}`} p={p} s={s} side="sell" max={maxSize} />)}
          {bids.map(([p, s], i) => <DepthRow key={`b${i}`} p={p} s={s} side="buy" max={maxSize} />)}
        </div>
      )}
    </div>
  );
}
