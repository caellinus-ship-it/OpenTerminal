import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { fmtPrice } from "../lib/format";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { PanelMessage } from "../components/Panel";

function countdown(ms: number | null): string {
  if (!ms) return "—";
  const diff = ms - Date.now();
  if (diff <= 0) return "now";
  const h = Math.floor(diff / 3600000);
  const m = Math.floor((diff % 3600000) / 60000);
  return `${h}h ${m}m`;
}

export function FundingPanel() {
  const { data, isLoading } = useQuery({
    queryKey: ["fundingRates"], queryFn: api.fundingRates, refetchInterval: 30000,
  });

  if (isLoading) return <PanelMessage>Loading funding rates…</PanelMessage>;
  if (!data) return <PanelMessage>No funding data.</PanelMessage>;

  const maxAbs = Math.max(5, ...data.rates.map((r) => Math.abs(r.annualized_pct)));

  return (
    <div className="flex h-full flex-col text-xs">
      <div className="flex items-center justify-between border-b border-term-border px-2 py-1">
        <span className="text-[11px] text-term-dim">
          Perp funding · avg ann <span className={`tnum font-bold ${(data.avg_annualized_pct ?? 0) >= 0 ? "text-term-up" : "text-term-down"}`}>{data.avg_annualized_pct}%</span>
        </span>
        <FreshnessBadge f={data.freshness} src={data.source} />
      </div>
      <div className="flex items-center justify-between px-2 py-0.5 text-[9px] text-term-dim">
        <span>shorts pay ◂</span><span>coin</span><span>▸ longs pay</span>
      </div>
      <div className="min-h-0 flex-1 overflow-auto px-1">
        {data.rates.map((r) => {
          const pos = r.annualized_pct >= 0;
          const w = (Math.abs(r.annualized_pct) / maxAbs) * 42;
          return (
            <div key={r.coin} className="flex items-center gap-1 border-b border-term-border/30 py-1">
              <div className="flex w-[42%] justify-end">
                {!pos && <div className="h-3 bg-term-down/50" style={{ width: `${w}%` }} />}
              </div>
              <div className="w-16 text-center">
                <div className="font-semibold">{r.coin}</div>
                <div className="text-[9px] text-term-dim">{fmtPrice(r.price)}</div>
              </div>
              <div className="flex w-[42%] justify-start">
                {pos && <div className="h-3 bg-term-up/50" style={{ width: `${w}%` }} />}
              </div>
              <div className="w-14 text-right">
                <div className={`tnum ${pos ? "text-term-up" : "text-term-down"}`}>{r.annualized_pct}%</div>
                <div className="text-[9px] text-term-dim">{countdown(r.next_funding_time)}</div>
              </div>
            </div>
          );
        })}
      </div>
      <div className="border-t border-term-border px-2 py-0.5 text-[9px] text-term-dim">
        annualized · negative = bearish crowding (shorts pay)
      </div>
    </div>
  );
}
