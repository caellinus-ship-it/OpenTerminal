import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { fmtNum, deltaClass } from "../lib/format";
import { PanelMessage } from "../components/Panel";

function Stat({ label, value, cls }: { label: string; value: string; cls?: string }) {
  return (
    <div className="flex flex-col rounded border border-term-border/50 bg-term-head px-2 py-1.5">
      <span className="text-[10px] text-term-dim">{label}</span>
      <span className={`tnum text-sm font-bold ${cls ?? ""}`}>{value}</span>
    </div>
  );
}

export function DividendsPanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const { data, isLoading } = useQuery({
    queryKey: ["dividends", symbol],
    queryFn: () => api.dividends(symbol),
    staleTime: 86400_000,
  });

  if (isLoading) return <PanelMessage>Loading dividend history…</PanelMessage>;
  if (!data) return <PanelMessage>No data for {symbol}.</PanelMessage>;
  if (!data.pays_dividend) return <PanelMessage>{symbol} does not pay a dividend.</PanelMessage>;

  const maxAnnual = Math.max(1e-6, ...(data.annual ?? []).map((a) => a.total));

  return (
    <div className="flex h-full flex-col p-2 text-xs">
      <div className="mb-1 flex items-baseline gap-2">
        <span className="text-sm font-bold">{symbol}</span>
        <span className="text-term-dim">{data.cadence} · last {data.last_payment?.date} ${fmtNum(data.last_payment?.amount ?? 0, 4)}</span>
      </div>
      <div className="grid grid-cols-4 gap-1.5">
        <Stat label="Fwd Yield" value={data.forward_yield_pct != null ? `${data.forward_yield_pct}%` : "—"} cls="text-term-accent" />
        <Stat label="TTM / share" value={`$${fmtNum(data.ttm_dividend ?? 0, 2)}`} />
        <Stat label="YoY Growth" value={data.annual_growth_pct != null ? `${data.annual_growth_pct}%` : "—"} cls={deltaClass(data.annual_growth_pct)} />
        <Stat label="Cadence" value={data.cadence ?? "—"} />
      </div>

      <div className="mt-3 text-[10px] uppercase tracking-wide text-term-dim">Annual dividend / share</div>
      <div className="mt-1 min-h-0 flex-1 overflow-auto">
        {data.annual?.slice().reverse().map((a) => (
          <div key={a.year} className="flex items-center gap-2 py-0.5">
            <span className="tnum w-10 text-term-dim">{a.year}</span>
            <div className="h-3 rounded-sm bg-term-accent/50" style={{ width: `${(a.total / maxAnnual) * 70}%` }} />
            <span className="tnum text-[10px] text-term-text">${fmtNum(a.total, 2)}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
