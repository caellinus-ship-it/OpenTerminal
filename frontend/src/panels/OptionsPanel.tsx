import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, type OptionRow } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { fmtNum, fmtPrice } from "../lib/format";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { PanelMessage } from "../components/Panel";

function Side({ rows, spot, side }: { rows: OptionRow[]; spot: number | null; side: "C" | "P" }) {
  return (
    <table className="w-full text-[10px]">
      <thead className="sticky top-0 bg-term-panel text-term-dim">
        <tr>
          <th className="text-left">K</th><th className="text-right">Bid</th>
          <th className="text-right">Ask</th><th className="text-right">IV</th>
          <th className="text-right">Δ</th><th className="text-right">Γ</th><th className="text-right">Θ</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.strike} className={`border-b border-term-border/20 ${r.itm ? "bg-term-up/5" : ""}`}>
            <td className={`font-semibold ${side === "C" ? "text-term-up" : "text-term-down"}`}>{fmtNum(r.strike, 0)}</td>
            <td className="tnum text-right">{fmtPrice(r.bid)}</td>
            <td className="tnum text-right">{fmtPrice(r.ask)}</td>
            <td className="tnum text-right text-term-accent">{r.iv ? r.iv.toFixed(0) : "—"}</td>
            <td className="tnum text-right">{r.delta?.toFixed(2) ?? "—"}</td>
            <td className="tnum text-right">{r.gamma?.toFixed(3) ?? "—"}</td>
            <td className="tnum text-right">{r.theta?.toFixed(2) ?? "—"}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function OptionsPanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const [exp, setExp] = useState<string | undefined>(undefined);
  const { data, isLoading } = useQuery({
    queryKey: ["optionChain", symbol, exp],
    queryFn: () => api.optionChain(symbol, exp),
  });

  if (isLoading) return <PanelMessage>Loading chain…</PanelMessage>;
  if (!data || !data.expiration) return <PanelMessage>No options for {symbol}.</PanelMessage>;

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-term-border px-2 py-1 text-[11px]">
        <div className="flex items-center gap-2">
          <span className="font-bold">{symbol}</span>
          <span className="text-term-dim">spot {fmtPrice(data.spot)}</span>
          <select value={data.expiration} onChange={(e) => setExp(e.target.value)}
            className="bg-term-head px-1 py-0.5 text-[10px] outline-none">
            {data.expirations.map((e) => <option key={e} value={e}>{e} ({data.days_to_exp}d)</option>)}
          </select>
        </div>
        <FreshnessBadge f="~15m DELAYED" src="yfinance · BS greeks" />
      </div>
      <div className="grid min-h-0 flex-1 grid-cols-2 gap-px overflow-auto">
        <div className="overflow-auto"><div className="bg-term-head px-1 text-[10px] text-term-up">CALLS</div><Side rows={data.calls} spot={data.spot} side="C" /></div>
        <div className="overflow-auto"><div className="bg-term-head px-1 text-[10px] text-term-down">PUTS</div><Side rows={data.puts} spot={data.spot} side="P" /></div>
      </div>
    </div>
  );
}
