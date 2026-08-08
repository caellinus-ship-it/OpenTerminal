import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, type StmtTable } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { fmtCompact } from "../lib/format";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { PanelMessage } from "../components/Panel";

const TABS = [
  { key: "income", label: "Income" },
  { key: "balance", label: "Balance" },
  { key: "cashflow", label: "Cash Flow" },
] as const;

function Table({ t }: { t: StmtTable }) {
  if (!t.rows.length) return <PanelMessage>No data.</PanelMessage>;
  return (
    <table className="w-full text-[11px]">
      <thead className="sticky top-0 bg-term-panel">
        <tr className="text-term-dim">
          <th className="py-1 pl-2 text-left">Line item</th>
          {t.periods.map((p) => <th key={p} className="px-2 text-right">{p.slice(0, 7)}</th>)}
        </tr>
      </thead>
      <tbody>
        {t.rows.map((r) => (
          <tr key={r.label} className="border-b border-term-border/30 hover:bg-term-head">
            <td className="py-0.5 pl-2 text-term-text">{r.label}</td>
            {r.values.map((v, i) => (
              <td key={i} className="tnum px-2 text-right text-term-dim">{v == null ? "—" : fmtCompact(v)}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function FundamentalsPanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const [tab, setTab] = useState<(typeof TABS)[number]["key"]>("income");
  const { data, isLoading } = useQuery({
    queryKey: ["fundamentals", symbol],
    queryFn: () => api.fundamentals(symbol),
  });

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-term-border px-2 py-1">
        <div className="flex items-center gap-2">
          <span className="font-bold">{symbol}</span>
          <div className="flex gap-1">
            {TABS.map((t) => (
              <button key={t.key} onClick={() => setTab(t.key)}
                className={`rounded px-1.5 py-0.5 text-[10px] ${tab === t.key ? "bg-term-accent text-black" : "text-term-dim hover:text-term-text"}`}>
                {t.label}
              </button>
            ))}
          </div>
        </div>
        <FreshnessBadge f="EOD" src="yfinance" />
      </div>
      <div className="min-h-0 flex-1 overflow-auto">
        {isLoading ? <PanelMessage>Loading statements…</PanelMessage> : data ? <Table t={data[tab]} /> : <PanelMessage>No data.</PanelMessage>}
      </div>
    </div>
  );
}
