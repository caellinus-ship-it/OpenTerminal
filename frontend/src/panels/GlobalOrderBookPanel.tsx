import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useStore } from "../store/useStore";
import { fmtPrice, fmtPct } from "../lib/format";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { PanelMessage } from "../components/Panel";

const sz = (v: number | null) => v == null ? "—" : v.toLocaleString("en-US", { maximumFractionDigits: 2 });

export function GlobalOrderBookPanel() {
  const [asset, setAsset] = useState<"crypto" | "equity">("crypto");
  const cryptoList = useStore((s) => s.cryptoWatchlist);
  const eqList = useStore((s) => s.watchlist);
  const setActiveCrypto = useStore((s) => s.setActiveCrypto);
  const setActiveSymbol = useStore((s) => s.setActiveSymbol);

  const symbols = asset === "crypto" ? cryptoList : eqList;
  const { data, isLoading } = useQuery({
    queryKey: ["bookSummary", asset, symbols],
    queryFn: () => (asset === "crypto" ? api.cxBookSummary(symbols) : api.eqBookSummary(symbols)),
    // Each crypto refetch fans out to one Coinbase order-book call PER COIN
    // server-side, so this interval multiplies by the watchlist length (36 by
    // default). At the old 3s it sustained ~12 req/s against Coinbase for a
    // panel that's a spread overview, not an execution surface. Kept just
    // above the server's cache TTL so consecutive polls hit cache.
    refetchInterval: asset === "crypto" ? 6000 : 5000,
    enabled: symbols.length > 0,
  });

  return (
    <div className="flex h-full flex-col text-xs">
      <div className="flex items-center justify-between border-b border-term-border px-2 py-1">
        <div className="flex overflow-hidden rounded border border-term-border text-[10px]">
          {(["crypto", "equity"] as const).map((a) => (
            <button key={a} onClick={() => setAsset(a)}
              className={`px-2 py-0.5 ${asset === a ? "bg-term-accent text-black" : "text-term-dim"}`}>{a === "crypto" ? "Crypto" : "Stocks"}</button>
          ))}
        </div>
        <FreshnessBadge f={asset === "crypto" ? "LIVE" : "IEX-only (~2-5% vol)"} src={asset === "crypto" ? "coinbase" : "alpaca"} />
      </div>
      {isLoading && !data ? <PanelMessage>Loading order books…</PanelMessage> : (
        <div className="min-h-0 flex-1 overflow-auto">
          <table className="w-full text-[11px]">
            <thead className="sticky top-0 bg-term-panel text-term-dim">
              <tr className="text-right">
                <th className="py-1 pl-2 text-left">Symbol</th>
                <th>Bid</th><th>×</th><th>Ask</th><th>×</th><th className="pr-2">Spr%</th>
              </tr>
            </thead>
            <tbody>
              {data?.rows.map((r) => (
                <tr key={r.symbol}
                    onClick={() => asset === "crypto" ? setActiveCrypto(r.symbol) : setActiveSymbol(r.symbol)}
                    className="cursor-pointer border-b border-term-border/30 text-right hover:bg-term-head">
                  <td className="py-1 pl-2 text-left font-semibold">{r.symbol.replace("-USD", "")}</td>
                  <td className="tnum text-term-up">{fmtPrice(r.bid)}</td>
                  <td className="tnum text-[9px] text-term-dim">{sz(r.bid_size)}</td>
                  <td className="tnum text-term-down">{fmtPrice(r.ask)}</td>
                  <td className="tnum text-[9px] text-term-dim">{sz(r.ask_size)}</td>
                  <td className={`tnum pr-2 ${(r.spread_pct ?? 0) > 0.5 ? "text-term-down" : "text-term-dim"}`}>{fmtPct(r.spread_pct)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
