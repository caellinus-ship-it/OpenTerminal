import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useStore } from "../store/useStore";
import { fmtNum, fmtCompact, fmtPct, deltaClass } from "../lib/format";
import { PanelMessage } from "../components/Panel";

function Metric({ label, value, cls, hint }: { label: string; value: string; cls?: string; hint?: string }) {
  return (
    <div className="flex flex-col rounded border border-term-border/50 bg-term-head px-2 py-1.5">
      <span className="text-[10px] text-term-dim">{label}</span>
      <span className={`tnum text-sm font-bold ${cls ?? ""}`}>{value}</span>
      {hint && <span className="text-[9px] text-term-dim">{hint}</span>}
    </div>
  );
}

export function RiskPanel() {
  const setActiveSymbol = useStore((s) => s.setActiveSymbol);
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["risk"], queryFn: api.risk, retry: 3, refetchInterval: 30000,
  });

  if (isLoading) return <PanelMessage>Computing portfolio risk…</PanelMessage>;
  if (isError) { const km = String((error as Error)?.message ?? "").includes("424");
    return <PanelMessage>{km ? "Alpaca keys not configured — risk analytics unavailable." : "Connecting…"}</PanelMessage>; }
  if (!data || data.positions === 0)
    return <PanelMessage>{data?.message ?? "No positions"} · equity ${fmtCompact(data?.equity)}. Place paper trades to see risk analytics.</PanelMessage>;

  return (
    <div className="flex h-full flex-col p-2 text-xs">
      <div className="grid grid-cols-3 gap-1.5">
        <Metric label="Portfolio β" value={fmtNum(data.portfolio_beta, 2)}
          cls={(data.portfolio_beta ?? 1) > 1.1 ? "text-term-down" : (data.portfolio_beta ?? 1) < 0.9 ? "text-term-up" : ""}
          hint="vs SPY" />
        <Metric label="Annual Vol" value={data.annual_vol_pct != null ? `${data.annual_vol_pct}%` : "—"} />
        <Metric label="VaR 95% (1d)" value={data.var_95_daily_pct != null ? `${data.var_95_daily_pct}%` : "—"} cls="text-term-down" />
        <Metric label="Max Drawdown" value={`-${data.max_drawdown_pct}%`} cls="text-term-down" hint="180d blended" />
        <Metric label="Concentration" value={data.concentration_label ?? "—"}
          cls={data.concentration_label === "High" ? "text-term-down" : data.concentration_label === "Diversified" ? "text-term-up" : ""}
          hint={`HHI ${fmtNum(data.concentration_hhi, 3)}`} />
        <Metric label="Cash" value={data.cash_pct != null ? `${data.cash_pct}%` : "—"} />
      </div>

      <div className="mt-3 text-[10px] uppercase tracking-wide text-term-dim">Holdings · {data.positions}</div>
      <div className="mt-1 min-h-0 flex-1 overflow-auto">
        <table className="w-full">
          <thead className="sticky top-0 bg-term-panel text-term-dim">
            <tr className="text-left"><th className="py-1">Sym</th><th className="text-right">Weight</th><th className="text-right">β</th><th className="text-right">Vol</th><th className="text-right">P&L%</th></tr>
          </thead>
          <tbody>
            {data.holdings?.map((h) => (
              <tr key={h.symbol} onClick={() => setActiveSymbol(h.symbol)} className="cursor-pointer border-b border-term-border/30 hover:bg-term-head">
                <td className="py-1 font-semibold">{h.symbol}</td>
                <td className="tnum text-right">
                  <span className="inline-block h-1.5 rounded bg-term-accent/50 align-middle" style={{ width: `${Math.min(h.weight_pct, 100) * 0.5}px` }} />
                  <span className="ml-1">{h.weight_pct}%</span>
                </td>
                <td className="tnum text-right">{h.beta != null ? fmtNum(h.beta, 2) : "—"}</td>
                <td className="tnum text-right text-term-dim">{h.annual_vol_pct != null ? `${h.annual_vol_pct}%` : "—"}</td>
                <td className={`tnum text-right ${deltaClass(h.unrealized_pl_pct)}`}>{fmtPct(h.unrealized_pl_pct)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
