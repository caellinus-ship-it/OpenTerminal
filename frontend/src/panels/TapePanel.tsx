import { useEffect, useRef, useState } from "react";
import { useStore } from "../store/useStore";
import { openTapeStream, type Trade } from "../lib/ws";
import { fmtPrice } from "../lib/format";
import { FreshnessBadge } from "../components/FreshnessBadge";

const fmtSize = (v: number | null) => v == null ? "—" : v.toLocaleString("en-US", { maximumFractionDigits: 4 });
const fmtTime = (iso: string) => { try { return new Date(iso).toLocaleTimeString("en-US", { hour12: false }); } catch { return ""; } };

export function TapePanel() {
  const cryptoList = useStore((s) => s.cryptoWatchlist);
  const eqList = useStore((s) => s.watchlist);
  const setActiveCrypto = useStore((s) => s.setActiveCrypto);
  const setActiveSymbol = useStore((s) => s.setActiveSymbol);

  const [scope, setScope] = useState<"all" | "crypto" | "equity">("all");
  const [filter, setFilter] = useState("");        // single-symbol filter
  const [trades, setTrades] = useState<Trade[]>([]);
  const bufRef = useRef<Trade[]>([]);

  // subscribe to the whole configured universe; filter client-side
  useEffect(() => {
    const crypto = scope === "equity" ? [] : cryptoList;
    const equity = scope === "crypto" ? [] : eqList;
    const stop = openTapeStream(crypto, equity, (t) => {
      bufRef.current = [t, ...bufRef.current].slice(0, 200);
    });
    const iv = setInterval(() => setTrades([...bufRef.current]), 300);
    return () => { stop(); clearInterval(iv); };
  }, [scope, cryptoList, eqList]);

  const f = filter.trim().toUpperCase();
  const shown = trades.filter((t) => {
    if (!f) return true;
    const base = t.symbol.replace("-USD", "");
    return base === f || t.symbol === f;
  });

  // running buy/sell pressure over the shown window
  let buyVol = 0, sellVol = 0;
  for (const t of shown) {
    const v = (t.price ?? 0) * (t.size ?? 0);
    if (t.side === "buy") buyVol += v; else sellVol += v;
  }
  const tot = buyVol + sellVol || 1;

  return (
    <div className="flex h-full flex-col text-xs">
      <div className="flex items-center gap-1 border-b border-term-border px-2 py-1">
        <div className="flex overflow-hidden rounded border border-term-border text-[10px]">
          {(["all", "crypto", "equity"] as const).map((s) => (
            <button key={s} onClick={() => setScope(s)}
              className={`px-2 py-0.5 ${scope === s ? "bg-term-accent text-black" : "text-term-dim"}`}>
              {s === "all" ? "All" : s === "crypto" ? "Crypto" : "Stocks"}</button>
          ))}
        </div>
        <input value={filter} onChange={(e) => setFilter(e.target.value.toUpperCase())}
          placeholder="filter symbol…" className="w-24 bg-term-head px-2 py-0.5 outline-none placeholder:text-term-dim" />
        {filter && <button onClick={() => setFilter("")} className="text-term-dim hover:text-term-text">✕</button>}
        <FreshnessBadge f="LIVE" src="coinbase + alpaca" />
      </div>

      {/* buy/sell pressure bar */}
      <div className="flex h-1.5 w-full">
        <div className="bg-term-up" style={{ width: `${(buyVol / tot) * 100}%` }} title={`buys ${Math.round(buyVol).toLocaleString()}`} />
        <div className="bg-term-down" style={{ width: `${(sellVol / tot) * 100}%` }} title={`sells ${Math.round(sellVol).toLocaleString()}`} />
      </div>

      <div className="min-h-0 flex-1 overflow-auto">
        <table className="w-full text-[10px]">
          <tbody>
            {shown.length === 0 && <tr><td className="px-2 py-2 text-term-dim">Waiting for trades…</td></tr>}
            {shown.map((t, i) => (
              <tr key={i}
                  onClick={() => t.asset === "crypto" ? setActiveCrypto(t.symbol) : setActiveSymbol(t.symbol)}
                  className="cursor-pointer border-b border-term-border/20 hover:bg-term-head">
                <td className="py-0.5 pl-2 text-term-dim">{fmtTime(t.time)}</td>
                <td className="font-semibold">{t.symbol.replace("-USD", "")}</td>
                <td className={`font-bold uppercase ${t.side === "buy" ? "text-term-up" : "text-term-down"}`}>{t.side === "buy" ? "B" : "S"}</td>
                <td className={`tnum text-right ${t.side === "buy" ? "text-term-up" : "text-term-down"}`}>{fmtPrice(t.price)}</td>
                <td className="tnum pr-2 text-right text-term-dim">{fmtSize(t.size)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
