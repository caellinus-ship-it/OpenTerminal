import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { fmtCompact } from "../lib/format";
import { PanelMessage } from "../components/Panel";

const SENTIMENT_CLS: Record<string, string> = {
  Bullish: "bg-term-up/15 text-term-up border-term-up/40",
  Bearish: "bg-term-down/15 text-term-down border-term-down/40",
  Neutral: "bg-yellow-500/10 text-yellow-400 border-yellow-500/30",
};

const TYPE_CLS: Record<string, string> = {
  buy: "text-term-up", sell: "text-term-down", other: "text-term-dim",
};

export function InsidersPanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const [tab, setTab] = useState<"txns" | "roster">("txns");
  const { data, isLoading } = useQuery({
    queryKey: ["insiders", symbol],
    queryFn: () => api.insiders(symbol),
    staleTime: 3600_000,
  });

  if (isLoading) return <PanelMessage>Loading insider activity…</PanelMessage>;
  if (!data) return <PanelMessage>No insider data for {symbol}.</PanelMessage>;

  const net = data.summary["Net Shares Purchased (Sold)"];

  return (
    <div className="flex h-full flex-col text-xs">
      <div className="flex items-center justify-between border-b border-term-border px-2 py-1">
        <div className="flex items-center gap-2">
          <span className="font-bold">{symbol}</span>
          <span className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${SENTIMENT_CLS[data.sentiment]}`}>{data.sentiment}</span>
          <span className="text-[10px] text-term-dim">{data.recent_buys}B / {data.recent_sells}S recent</span>
        </div>
        <div className="flex gap-1">
          {(["txns", "roster"] as const).map((t) => (
            <button key={t} onClick={() => setTab(t)}
              className={`rounded px-1.5 py-0.5 text-[10px] ${tab === t ? "bg-term-accent text-black" : "text-term-dim hover:text-term-text"}`}>
              {t === "txns" ? "Transactions" : "Roster"}
            </button>
          ))}
        </div>
      </div>

      {net && (
        <div className="flex items-center justify-around border-b border-term-border py-1 text-[10px]">
          <span className="text-term-dim">6mo net <span className={`tnum font-bold ${(net.shares ?? 0) >= 0 ? "text-term-up" : "text-term-down"}`}>{fmtCompact(net.shares)}</span> sh</span>
          <span className="text-term-dim">buys <span className="tnum text-term-up">{fmtCompact(data.summary["Purchases"]?.shares)}</span></span>
          <span className="text-term-dim">sells <span className="tnum text-term-down">{fmtCompact(data.summary["Sales"]?.shares)}</span></span>
        </div>
      )}

      <div className="min-h-0 flex-1 overflow-auto">
        {tab === "txns" ? (
          data.transactions.length === 0 ? <PanelMessage>No recent transactions.</PanelMessage> : (
            <table className="w-full">
              <tbody>
                {data.transactions.map((x, i) => (
                  <tr key={i} className="border-b border-term-border/30">
                    <td className="tnum py-1 pl-2 text-[10px] text-term-dim">{x.date}</td>
                    <td className={`py-1 text-[10px] font-semibold uppercase ${TYPE_CLS[x.type]}`}>{x.type}</td>
                    <td className="py-1 text-[10px]">{x.insider}<span className="ml-1 text-term-dim">{x.position}</span></td>
                    <td className="tnum py-1 pr-2 text-right text-[10px]">{fmtCompact(x.shares)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )
        ) : (
          <table className="w-full">
            <tbody>
              {data.roster.map((r, i) => (
                <tr key={i} className="border-b border-term-border/30">
                  <td className="py-1 pl-2 text-[10px] font-semibold">{r.name}</td>
                  <td className="py-1 text-[10px] text-term-dim">{r.position}</td>
                  <td className="tnum py-1 pr-2 text-right text-[10px]">{fmtCompact(r.shares_owned)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      <div className="border-t border-term-border px-2 py-0.5 text-[9px] text-term-dim">{data.source}</div>
    </div>
  );
}
