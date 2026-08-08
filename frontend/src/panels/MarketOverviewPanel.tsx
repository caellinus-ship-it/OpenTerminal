import { useQuery } from "@tanstack/react-query";
import { api, type MktRow } from "../lib/api";
import { fmtPrice, fmtPct, deltaClass } from "../lib/format";
import { PanelMessage } from "../components/Panel";

function Group({ title, rows }: { title: string; rows: MktRow[] }) {
  return (
    <div>
      <div className="mb-0.5 mt-1.5 text-[10px] font-bold uppercase tracking-wide text-term-accent">{title}</div>
      {rows.map((r) => (
        <div key={r.symbol} className="flex items-center justify-between border-b border-term-border/30 py-0.5">
          <span className="font-semibold">{r.name}</span>
          <span className="flex items-baseline gap-2">
            <span className="tnum">{fmtPrice(r.price)}</span>
            <span className={`tnum w-16 text-right text-[10px] ${deltaClass(r.change_pct)}`}>{fmtPct(r.change_pct)}</span>
          </span>
        </div>
      ))}
    </div>
  );
}

export function MarketOverviewPanel() {
  const { data, isLoading } = useQuery({ queryKey: ["marketOverview"], queryFn: api.marketOverview, refetchInterval: 30000 });
  if (isLoading) return <PanelMessage>Loading markets…</PanelMessage>;
  if (!data) return <PanelMessage>No data.</PanelMessage>;
  return (
    <div className="h-full overflow-auto p-2 text-[11px]">
      <Group title="Indices" rows={data.indices} />
      <Group title="Commodities" rows={data.commodities} />
      <Group title="Rates & FX" rows={data.rates_fx} />
    </div>
  );
}
