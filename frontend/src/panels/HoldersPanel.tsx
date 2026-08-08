import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { fmtCompact } from "../lib/format";
import { PanelMessage } from "../components/Panel";

const pct = (v: number | null) => v == null ? "—" : `${(v * 100).toFixed(2)}%`;

export function HoldersPanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const [tab, setTab] = useState<"inst" | "funds">("inst");
  const { data, isLoading } = useQuery({ queryKey: ["holders", symbol], queryFn: () => api.holders(symbol), staleTime: 3600_000 });
  if (isLoading) return <PanelMessage>Loading ownership…</PanelMessage>;
  if (!data) return <PanelMessage>No data for {symbol}.</PanelMessage>;
  const rows = tab === "inst" ? data.institutional : data.mutual_funds;
  const m = data.major;

  return (
    <div className="flex h-full flex-col text-[11px]">
      <div className="flex items-center justify-between border-b border-term-border px-2 py-1">
        <span className="font-bold">{symbol} ownership</span>
        <div className="flex gap-1">
          {(["inst", "funds"] as const).map((t) => (
            <button key={t} onClick={() => setTab(t)} className={`rounded px-1.5 py-0.5 text-[10px] ${tab === t ? "bg-term-accent text-black" : "text-term-dim"}`}>{t === "inst" ? "Institutions" : "Funds"}</button>
          ))}
        </div>
      </div>
      <div className="flex justify-around border-b border-term-border py-1 text-center text-[10px]">
        <span className="text-term-dim">Institutions <b className="text-term-text">{pct(m.institutions_pct)}</b></span>
        <span className="text-term-dim">Insiders <b className="text-term-text">{pct(m.insiders_pct)}</b></span>
        <span className="text-term-dim">Holders <b className="text-term-text">{m.institutions_count != null ? fmtCompact(m.institutions_count) : "—"}</b></span>
      </div>
      <div className="min-h-0 flex-1 overflow-auto">
        <table className="w-full">
          <thead className="sticky top-0 bg-term-panel text-term-dim"><tr className="text-left"><th className="py-1 pl-2">Holder</th><th className="text-right">Shares</th><th className="text-right">Value</th><th className="pr-2 text-right">% Held</th></tr></thead>
          <tbody>
            {rows.length === 0 && <tr><td colSpan={4} className="py-2 text-center text-term-dim">No data.</td></tr>}
            {rows.map((h, i) => (
              <tr key={i} className="border-b border-term-border/30">
                <td className="py-1 pl-2">{h.holder}</td>
                <td className="tnum text-right">{fmtCompact(h.shares)}</td>
                <td className="tnum text-right">{fmtCompact(h.value)}</td>
                <td className="tnum pr-2 text-right">{pct(h.pct_held)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
