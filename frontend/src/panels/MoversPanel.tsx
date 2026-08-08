import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useStore } from "../store/useStore";
import { fmtPrice, fmtPct, fmtCompact, deltaClass } from "../lib/format";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { PanelMessage } from "../components/Panel";

export function MoversPanel() {
  const setActiveSymbol = useStore((s) => s.setActiveSymbol);
  const { data, isLoading } = useQuery({ queryKey: ["movers"], queryFn: api.movers, refetchInterval: 30000 });
  if (isLoading) return <PanelMessage>Loading movers…</PanelMessage>;
  if (!data) return <PanelMessage>No data.</PanelMessage>;

  const Col = ({ title, rows, active }: { title: string; rows: { symbol: string; change_pct: number | null; price?: number | null }[]; active?: { symbol: string; volume: number | null }[] }) => (
    <div className="min-w-0 flex-1">
      <div className="mb-1 text-[10px] font-bold uppercase tracking-wide text-term-dim">{title}</div>
      {(active ?? rows).map((r: any) => (
        <div key={r.symbol} onClick={() => setActiveSymbol(r.symbol)} className="flex cursor-pointer items-center justify-between border-b border-term-border/30 py-0.5 hover:bg-term-head">
          <span className="font-semibold">{r.symbol}</span>
          {active ? <span className="tnum text-[10px] text-term-dim">{fmtCompact(r.volume)}</span>
                  : <span className={`tnum ${deltaClass(r.change_pct)}`}>{fmtPct(r.change_pct)}</span>}
        </div>
      ))}
    </div>
  );

  return (
    <div className="flex h-full flex-col text-[11px]">
      <div className="flex items-center justify-between border-b border-term-border px-2 py-1">
        <span className="font-bold">Market Movers</span>
        <FreshnessBadge f={data ? "IEX-only (~2-5% vol)" : undefined} src="alpaca" />
      </div>
      <div className="flex min-h-0 flex-1 gap-3 overflow-auto p-2">
        <Col title="▲ Gainers" rows={data.gainers} />
        <Col title="▼ Losers" rows={data.losers} />
        <Col title="● Most Active" rows={[]} active={data.most_active} />
      </div>
    </div>
  );
}
