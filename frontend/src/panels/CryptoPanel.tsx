import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useStore } from "../store/useStore";
import { openCryptoStream, type CryptoTick } from "../lib/ws";
import { fmtPrice, fmtPct, fmtCompact, deltaClass } from "../lib/format";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { SymbolInput } from "../components/SymbolInput";

export function CryptoPanel() {
  const activeCrypto = useStore((s) => s.activeCrypto);
  const setActiveCrypto = useStore((s) => s.setActiveCrypto);
  const COINS = useStore((s) => s.cryptoWatchlist);
  const addCrypto = useStore((s) => s.addCrypto);
  const removeCrypto = useStore((s) => s.removeCrypto);
  const [ticks, setTicks] = useState<Record<string, CryptoTick>>({});

  // live stream for the grid — re-subscribe whenever the coin list changes
  useEffect(() => {
    if (COINS.length === 0) return;
    const stop = openCryptoStream(COINS, (t) =>
      setTicks((prev) => ({ ...prev, [t.symbol]: t }))
    );
    return stop;
  }, [COINS]);

  // open price (for % change) from REST snapshot
  const { data: snap } = useQuery({
    queryKey: ["cxQuote", activeCrypto],
    queryFn: () => api.cxQuote(activeCrypto),
    refetchInterval: 15000,
  });
  const { data: book } = useQuery({
    queryKey: ["cxBook", activeCrypto],
    queryFn: () => api.cxOrderbook(activeCrypto),
    refetchInterval: 4000,
  });

  return (
    <div className="flex h-full flex-col p-2 text-xs">
      <div className="mb-1 flex items-center justify-between gap-2">
        <span className="font-bold">{activeCrypto}</span>
        <SymbolInput value="" onChange={(s) => addCrypto(s)} asset="crypto" width="w-24" clearOnSelect placeholder="+ coin…" />
        <FreshnessBadge f="LIVE" src="coinbase" />
      </div>
      <table className="w-full">
        <tbody>
          {COINS.map((c) => {
            const t = ticks[c];
            // live % from the WS tick (open_24h); fall back to REST snapshot
            const pct = t?.change_pct ?? (snap?.symbol === c ? snap?.change_pct ?? null : null);
            return (
              <tr key={c} onClick={() => setActiveCrypto(c)}
                  className={`group cursor-pointer border-b border-term-border/40 hover:bg-term-head ${activeCrypto === c ? "bg-term-head" : ""}`}>
                <td className="py-1 font-semibold">{c.replace("-USD", "")}</td>
                <td className="tnum py-1 text-right">{fmtPrice(t?.price ?? (snap?.symbol === c ? snap?.price : null))}</td>
                <td className={`tnum py-1 text-right ${deltaClass(pct)}`}>{fmtPct(pct)}</td>
                <td className="pl-1 pr-1 text-right">
                  <button onClick={(e) => { e.stopPropagation(); removeCrypto(c); }}
                          className="text-term-dim opacity-0 group-hover:opacity-100 hover:text-term-down">✕</button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>

      <div className="mt-2 text-[10px] uppercase tracking-wide text-term-dim">Order book · {activeCrypto}</div>
      <div className="mt-1 grid min-h-0 flex-1 grid-cols-2 gap-2 overflow-auto">
        <div>
          {book?.asks.slice(0, 8).reverse().map((a, i) => (
            <div key={i} className="flex justify-between"><span className="tnum text-term-down">{fmtPrice(a[0])}</span><span className="tnum text-term-dim">{fmtNum4(a[1])}</span></div>
          ))}
        </div>
        <div>
          {book?.bids.slice(0, 8).map((b, i) => (
            <div key={i} className="flex justify-between"><span className="tnum text-term-up">{fmtPrice(b[0])}</span><span className="tnum text-term-dim">{fmtNum4(b[1])}</span></div>
          ))}
        </div>
      </div>
      <div className="mt-1 text-right text-[10px] text-term-dim">24h vol {fmtCompact(ticks[activeCrypto]?.volume_24h)}</div>
    </div>
  );
}

const fmtNum4 = (v: number) => v.toLocaleString("en-US", { maximumFractionDigits: 4 });
