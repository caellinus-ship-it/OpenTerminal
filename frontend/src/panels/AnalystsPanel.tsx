import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { fmtPrice, deltaClass } from "../lib/format";
import { PanelMessage } from "../components/Panel";

const REC_CLS: Record<string, string> = {
  strong_buy: "bg-term-up/25 text-term-up border-term-up/50",
  buy: "bg-term-up/15 text-term-up border-term-up/40",
  hold: "bg-yellow-500/10 text-yellow-400 border-yellow-500/30",
  sell: "bg-term-down/15 text-term-down border-term-down/40",
  underperform: "bg-term-down/15 text-term-down border-term-down/40",
};

const DIST = [
  { key: "strong_buy", label: "Strong Buy", color: "#16c784" },
  { key: "buy", label: "Buy", color: "#4ade80" },
  { key: "hold", label: "Hold", color: "#facc15" },
  { key: "sell", label: "Sell", color: "#f87171" },
  { key: "strong_sell", label: "Strong Sell", color: "#ea3943" },
] as const;

export function AnalystsPanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const { data, isLoading } = useQuery({
    queryKey: ["analysts", symbol],
    queryFn: () => api.analysts(symbol),
    staleTime: 3600_000,
  });

  if (isLoading) return <PanelMessage>Loading analyst data…</PanelMessage>;
  if (!data) return <PanelMessage>No analyst coverage for {symbol}.</PanelMessage>;

  const total = DIST.reduce((s, d) => s + ((data.distribution as any)[d.key] || 0), 0);
  const rec = (data.recommendation || "").replace(/\s+/g, "_").toLowerCase();

  // price-target bar: low -> high with current + mean markers
  const lo = data.target_low ?? 0, hi = data.target_high ?? 1;
  const span = hi - lo || 1;
  const pos = (v: number | null) => v == null ? null : Math.max(0, Math.min(100, ((v - lo) / span) * 100));

  return (
    <div className="flex h-full flex-col overflow-auto p-2 text-xs">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-sm font-bold">{symbol}</span>
          {data.recommendation && <span className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold uppercase ${REC_CLS[rec] ?? "border-term-border text-term-dim"}`}>{data.recommendation}</span>}
          <span className="text-[10px] text-term-dim">{data.num_analysts ?? "—"} analysts</span>
        </div>
        {data.implied_upside_pct != null && (
          <div className="text-right">
            <div className="text-[9px] text-term-dim">implied upside</div>
            <div className={`tnum text-sm font-bold ${deltaClass(data.implied_upside_pct)}`}>{data.implied_upside_pct > 0 ? "+" : ""}{data.implied_upside_pct}%</div>
          </div>
        )}
      </div>

      {/* price target range bar */}
      {data.target_low != null && data.target_high != null && (
        <div className="mt-3">
          <div className="mb-1 flex justify-between text-[10px] text-term-dim">
            <span>${fmtPrice(data.target_low)}</span><span className="text-term-text">target range</span><span>${fmtPrice(data.target_high)}</span>
          </div>
          <div className="relative h-2 rounded bg-term-head">
            <div className="absolute h-full rounded bg-term-accent/30" style={{ left: 0, width: "100%" }} />
            {pos(data.target_mean) != null && <div className="absolute -top-1 h-4 w-0.5 bg-term-accent" style={{ left: `${pos(data.target_mean)}%` }} title="mean target" />}
            {pos(data.price) != null && <div className="absolute -top-1 h-4 w-0.5 bg-white" style={{ left: `${pos(data.price)}%` }} title="current" />}
          </div>
          <div className="mt-1 flex justify-between text-[10px]">
            <span className="text-term-dim">now <span className="tnum text-term-text">${fmtPrice(data.price)}</span></span>
            <span className="text-term-dim">mean <span className="tnum text-term-accent">${fmtPrice(data.target_mean)}</span></span>
          </div>
        </div>
      )}

      {/* rating distribution */}
      {total > 0 && (
        <div className="mt-3">
          <div className="mb-1 text-[10px] uppercase tracking-wide text-term-dim">Ratings ({total})</div>
          <div className="flex h-3 overflow-hidden rounded">
            {DIST.map((d) => {
              const n = (data.distribution as any)[d.key] || 0;
              return n ? <div key={d.key} style={{ width: `${(n / total) * 100}%`, background: d.color }} title={`${d.label}: ${n}`} /> : null;
            })}
          </div>
          <div className="mt-1 flex flex-wrap gap-x-3 text-[10px]">
            {DIST.map((d) => {
              const n = (data.distribution as any)[d.key] || 0;
              return n ? <span key={d.key} className="flex items-center gap-1"><span className="inline-block h-2 w-2 rounded-full" style={{ background: d.color }} />{d.label} {n}</span> : null;
            })}
          </div>
        </div>
      )}

      {/* recent actions */}
      {data.actions.length > 0 && (
        <div className="mt-3 min-h-0 flex-1">
          <div className="mb-1 text-[10px] uppercase tracking-wide text-term-dim">Recent actions</div>
          <table className="w-full">
            <tbody>
              {data.actions.map((a, i) => (
                <tr key={i} className="border-b border-term-border/30">
                  <td className="tnum py-0.5 text-[10px] text-term-dim">{a.date}</td>
                  <td className="py-0.5 text-[10px] font-semibold">{a.firm}</td>
                  <td className="py-0.5 text-[10px]">{a.to_grade}</td>
                  <td className="tnum py-0.5 pr-1 text-right text-[10px] text-term-accent">{a.target != null ? `$${fmtPrice(a.target)}` : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
