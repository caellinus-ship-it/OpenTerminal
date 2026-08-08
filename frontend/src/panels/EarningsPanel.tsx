import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { fmtNum, deltaClass } from "../lib/format";
import { PanelMessage } from "../components/Panel";

export function EarningsPanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const { data, isLoading } = useQuery({ queryKey: ["companyEarnings", symbol], queryFn: () => api.companyEarnings(symbol), staleTime: 3600_000 });
  if (isLoading) return <PanelMessage>Loading earnings…</PanelMessage>;
  if (!data) return <PanelMessage>No data for {symbol}.</PanelMessage>;
  const r = data.revisions;

  return (
    <div className="h-full overflow-auto p-2 text-[11px]">
      <div className="text-sm font-bold">{symbol}</div>

      <div className="mt-2 text-[10px] font-bold uppercase tracking-wide text-term-accent">Earnings surprises</div>
      <table className="mt-1 w-full">
        <thead className="text-term-dim"><tr className="text-left"><th>Period</th><th className="text-right">Actual</th><th className="text-right">Est</th><th className="text-right">Surprise</th></tr></thead>
        <tbody>
          {data.history.length === 0 && <tr><td colSpan={4} className="py-1 text-term-dim">No history.</td></tr>}
          {data.history.map((h, i) => (
            <tr key={i} className="border-b border-term-border/30">
              <td className="py-0.5">{h.period}</td>
              <td className="tnum text-right">{h.eps_actual != null ? `$${fmtNum(h.eps_actual, 2)}` : "—"}</td>
              <td className="tnum text-right text-term-dim">{h.eps_estimate != null ? `$${fmtNum(h.eps_estimate, 2)}` : "—"}</td>
              <td className={`tnum text-right ${deltaClass(h.surprise_pct)}`}>{h.surprise_pct != null ? `${(h.surprise_pct * 100).toFixed(1)}%` : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="mt-3 text-[10px] font-bold uppercase tracking-wide text-term-accent">Forward estimates</div>
      <table className="mt-1 w-full">
        <thead className="text-term-dim"><tr className="text-left"><th>Period</th><th className="text-right">Avg EPS</th><th className="text-right">Range</th><th className="text-right"># An.</th><th className="text-right">Growth</th></tr></thead>
        <tbody>
          {data.estimates.map((e, i) => (
            <tr key={i} className="border-b border-term-border/30">
              <td className="py-0.5">{e.period}</td>
              <td className="tnum text-right">{e.avg != null ? `$${fmtNum(e.avg, 2)}` : "—"}</td>
              <td className="tnum text-right text-term-dim">{e.low != null ? `${fmtNum(e.low, 2)}–${fmtNum(e.high, 2)}` : "—"}</td>
              <td className="tnum text-right">{e.num_analysts ?? "—"}</td>
              <td className={`tnum text-right ${deltaClass(e.growth)}`}>{e.growth != null ? `${(e.growth * 100).toFixed(0)}%` : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="mt-3 text-[10px] font-bold uppercase tracking-wide text-term-accent">EPS revisions (current Q)</div>
      <div className="mt-1 flex gap-3">
        <span className="text-term-up">↑ {r.up_7d ?? 0} (7d) · {r.up_30d ?? 0} (30d)</span>
        <span className="text-term-down">↓ {r.down_7d ?? 0} (7d) · {r.down_30d ?? 0} (30d)</span>
      </div>
    </div>
  );
}
