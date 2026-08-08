import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useStore, usePanelLink } from "../store/useStore";
import { fmtPrice, fmtPct, deltaClass } from "../lib/format";
import { PanelMessage } from "../components/Panel";
import { SymbolInput } from "../components/SymbolInput";
import { StockDetailModal } from "../components/StockDetailModal";

export function WatchlistPanel({ panelId }: { panelId?: string }) {
  const watchlist = useStore((s) => s.watchlist);
  const addToWatchlist = useStore((s) => s.addToWatchlist);
  const removeFromWatchlist = useStore((s) => s.removeFromWatchlist);
  const setChannelSymbol = useStore((s) => s.setChannelSymbol);
  const [link] = usePanelLink(panelId);
  const current = useStore((s) => (link !== "off" ? s.channels[link] : undefined));
  const [detail, setDetail] = useState<string | null>(null);

  // Clicking a row broadcasts to this watchlist's link channel so any panels on
  // the same channel follow along (a no-op when the watchlist is neutral). The
  // magnifying glass opens the detail window with company info + research links.
  const select = (sym: string) => { if (link !== "off") setChannelSymbol(link, sym); };

  const { data, isLoading } = useQuery({
    queryKey: ["watchlist", watchlist],
    queryFn: () => api.eqQuotes(watchlist),
    refetchInterval: 8000,
    enabled: watchlist.length > 0,
  });

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-1 border-b border-term-border p-1">
        <span className="text-[10px] text-term-dim">+</span>
        <SymbolInput value="" onChange={(s) => addToWatchlist(s)} width="w-full" clearOnSelect placeholder="add ticker…" />
      </div>
      {isLoading && !data ? (
        <PanelMessage>Loading quotes…</PanelMessage>
      ) : (
        <table className="w-full text-xs">
          <tbody>
            {watchlist.map((sym) => {
              const q = data?.find((x) => x.symbol === sym);
              return (
                <tr
                  key={sym}
                  onClick={() => select(sym)}
                  className={`group cursor-pointer border-b border-term-border/40 hover:bg-term-head ${current === sym ? "bg-term-head" : ""}`}
                >
                  <td className="py-1 pl-2 font-semibold">
                    <span className="inline-flex items-center gap-1.5">
                      {sym}
                      <button
                        onClick={(e) => { e.stopPropagation(); setDetail(sym); }}
                        className="text-sm leading-none text-term-dim opacity-0 group-hover:opacity-100 hover:text-term-accent"
                        title={`${sym} details & research links`}
                      >⌕</button>
                    </span>
                  </td>
                  <td className="tnum py-1 text-right">{fmtPrice(q?.price)}</td>
                  <td className={`tnum py-1 pr-1 text-right ${deltaClass(q?.change_pct)}`}>{fmtPct(q?.change_pct)}</td>
                  <td className="pr-2 text-right">
                    <button
                      onClick={(e) => { e.stopPropagation(); removeFromWatchlist(sym); }}
                      className="text-term-dim opacity-0 group-hover:opacity-100 hover:text-term-down"
                    >✕</button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
      {detail && <StockDetailModal symbol={detail} onClose={() => setDetail(null)} />}
    </div>
  );
}
