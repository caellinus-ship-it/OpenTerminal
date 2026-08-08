import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { fmtCompact, fmtNum, fmtPrice } from "../lib/format";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { PanelMessage } from "../components/Panel";

function Row({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex justify-between border-b border-term-border/40 py-1">
      <span className="text-term-dim">{k}</span>
      <span className="tnum font-medium">{v}</span>
    </div>
  );
}

export function OverviewPanel({ panelId }: { panelId?: string }) {
  const [activeSymbol] = usePanelSymbol(panelId);
  const { data, isLoading } = useQuery({
    queryKey: ["overview", activeSymbol],
    queryFn: () => api.eqOverview(activeSymbol),
  });

  if (isLoading) return <PanelMessage>Loading {activeSymbol}…</PanelMessage>;
  if (!data) return <PanelMessage>No data for {activeSymbol}</PanelMessage>;

  return (
    <div className="p-2 text-xs">
      <div className="mb-2 flex items-start justify-between">
        <div>
          <div className="text-sm font-bold">{data.name ?? data.symbol}</div>
          <div className="text-term-dim">{data.exchange} · {data.asset_type}</div>
        </div>
        <FreshnessBadge f={data.freshness} src={data.source} />
      </div>
      <Row k="Sector" v={data.sector ?? "—"} />
      <Row k="Industry" v={data.industry ?? "—"} />
      <Row k="Market Cap" v={fmtCompact(data.market_cap)} />
      <Row k="P/E (TTM)" v={fmtNum(data.pe_ratio)} />
      <Row k="EPS" v={fmtPrice(data.eps)} />
      <Row k="Beta" v={fmtNum(data.beta)} />
      <Row k="Div Yield" v={data.dividend_yield ? fmtNum(data.dividend_yield * 100) + "%" : "—"} />
      <Row k="52w High" v={fmtPrice(data.week52_high)} />
      <Row k="52w Low" v={fmtPrice(data.week52_low)} />
      <Row k="Avg Vol" v={fmtCompact(data.avg_volume)} />
      {data.description && (
        <p className="mt-2 leading-relaxed text-term-dim">{data.description.slice(0, 320)}…</p>
      )}
    </div>
  );
}
