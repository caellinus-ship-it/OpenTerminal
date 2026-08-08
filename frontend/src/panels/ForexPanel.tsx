import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { fmtNum, fmtPct, deltaClass } from "../lib/format";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { PanelMessage } from "../components/Panel";

export function ForexPanel() {
  const { data, isLoading } = useQuery({
    queryKey: ["forexGrid"],
    queryFn: api.forexGrid,
    refetchInterval: 30000,
  });

  if (isLoading) return <PanelMessage>Loading FX…</PanelMessage>;

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-end border-b border-term-border px-2 py-1">
        <FreshnessBadge f="~15m DELAYED" src="yfinance" />
      </div>
      <table className="w-full text-xs">
        <thead className="text-term-dim">
          <tr><th className="py-1 pl-2 text-left">Pair</th><th className="text-right">Rate</th><th className="pr-2 text-right">Chg %</th></tr>
        </thead>
        <tbody>
          {data?.map((q) => {
            const dec = q.symbol.includes("JPY") ? 3 : 5;
            return (
              <tr key={q.symbol} className="border-b border-term-border/40 hover:bg-term-head">
                <td className="py-1 pl-2 font-semibold">{q.symbol.slice(0, 3)}/{q.symbol.slice(3)}</td>
                <td className="tnum text-right">{fmtNum(q.price, dec)}</td>
                <td className={`tnum pr-2 text-right ${deltaClass(q.change_pct)}`}>{fmtPct(q.change_pct)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
