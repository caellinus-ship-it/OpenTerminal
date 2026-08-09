import { useQuery } from "@tanstack/react-query";
import { api, type EarningsMoveRow } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { PanelMessage } from "../components/Panel";

// Signed bars per quarter with the implied move drawn as a ±band. Bars that
// poke outside the band are the quarters the option market underpriced — which
// is the whole question this panel exists to answer, so it should be readable
// at a glance rather than requiring the reader to compare two numbers.
function MoveBars({ rows, implied }: { rows: EarningsMoveRow[]; implied?: number }) {
  if (!rows.length) return null;
  const W = 100, H = 46;
  const peak = Math.max(...rows.map((r) => r.abs_move_pct), implied ?? 0, 1) * 1.15;
  const mid = H / 2;
  const y = (v: number) => mid - (v / peak) * mid;
  const slot = W / rows.length;
  const bw = Math.max(1.2, slot * 0.62);

  return (
    <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" className="h-24 w-full"
         role="img" aria-label="Past post-earnings moves against the implied move band">
      {implied !== undefined && (
        <>
          <rect x="0" y={y(implied)} width={W} height={Math.max(0, y(-implied) - y(implied))}
                fill="rgba(245,166,35,0.09)" />
          {[implied, -implied].map((v) => (
            <line key={v} x1="0" x2={W} y1={y(v)} y2={y(v)}
                  stroke="#f5a623" strokeWidth="0.35" strokeDasharray="2 1.5" />
          ))}
        </>
      )}
      <line x1="0" x2={W} y1={mid} y2={mid} stroke="#3a3a3a" strokeWidth="0.3" />
      {rows.map((r, i) => {
        const cx = i * slot + slot / 2;
        const top = r.move_pct >= 0 ? y(r.move_pct) : mid;
        const h = Math.abs(y(r.move_pct) - mid);
        return (
          <rect key={r.date} x={cx - bw / 2} y={top} width={bw} height={Math.max(0.4, h)}
                fill={r.move_pct >= 0 ? "#16c784" : "#ea3943"} opacity={0.85} />
        );
      })}
    </svg>
  );
}

export function EarningsMovePanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const { data, isLoading } = useQuery({
    queryKey: ["earningsMove", symbol],
    queryFn: () => api.earningsMove(symbol),
    staleTime: 900000,
  });

  if (isLoading) return <PanelMessage>Loading earnings moves for {symbol}…</PanelMessage>;
  if (!data || data.error) return <PanelMessage>{data?.error ?? "No earnings data"} for {symbol}.</PanelMessage>;

  const imp = data.implied?.implied_move_pct;
  const reliable = !!data.implied?.reliable;
  const chrono = [...data.history].reverse();      // API returns newest-first
  const rich = data.implied_vs_median_pts !== undefined && data.implied_vs_median_pts > 0;

  return (
    <div className="flex h-full flex-col overflow-auto p-2 text-xs">
      <div className="flex items-center justify-between">
        <div>
          <span className="text-sm font-bold">{symbol} Earnings Move</span>
          <span className="ml-2 text-[10px] text-term-dim">implied vs actual</span>
        </div>
        <FreshnessBadge f={data.freshness} src={data.source} />
      </div>

      <div className="mt-1 text-[10px] text-term-dim">
        {data.next_earnings
          ? <>Next report <span className="font-bold text-term-text">{data.next_earnings}</span>
              {data.next_earnings_timing && data.next_earnings_timing !== "unknown"
                && <span> ({data.next_earnings_timing})</span>}</>
          : <>No upcoming earnings date published</>}
      </div>

      {/* Implied is only comparable to a one-session move when the expiry sits
          just past the announcement. When it doesn't, the backend withholds the
          verdict — say why instead of leaving an unexplained gap. */}
      {data.implied_warning && (
        <div className="mt-2 rounded border border-yellow-500/40 bg-yellow-500/10 px-2 py-1 text-[10px] leading-snug text-yellow-400">
          <span className="font-bold">Verdict withheld.</span> {data.implied_warning}
        </div>
      )}

      <div className="mt-2 grid grid-cols-2 gap-1.5">
        <div className={`rounded border px-2 py-1.5 ${reliable
          ? "border-term-accent/40 bg-term-accent/10" : "border-term-border/50 bg-term-head"}`}>
          <div className="text-[9px] uppercase tracking-wide text-term-dim">
            Implied move{!reliable && " (not event-scoped)"}
          </div>
          <div className={`tnum text-lg font-bold ${reliable ? "text-term-accent" : "text-term-dim"}`}>
            {imp !== undefined ? `±${imp.toFixed(2)}%` : "—"}
          </div>
          <div className="text-[9px] text-term-dim">
            {data.implied?.expiration ? `${data.implied.expiration} · ${data.implied.days_to_exp}d` : "no chain"}
          </div>
        </div>
        <div className="rounded border border-term-border/50 bg-term-head px-2 py-1.5">
          <div className="text-[9px] uppercase tracking-wide text-term-dim">Median actual</div>
          <div className="tnum text-lg font-bold">±{data.median_abs_move_pct.toFixed(2)}%</div>
          <div className="text-[9px] text-term-dim">
            {data.n_quarters}q · range {data.min_abs_move_pct}–{data.max_abs_move_pct}%
          </div>
        </div>
      </div>

      {data.premium_verdict && (
        <div className={`mt-1.5 rounded border px-2 py-1 text-[10px] leading-snug ${rich
          ? "border-term-down/40 bg-term-down/10 text-term-down"
          : "border-term-up/40 bg-term-up/10 text-term-up"}`}>
          <span className="font-bold">{rich ? "RICH" : "CHEAP"}</span> vs history — {data.premium_verdict}
          {data.exceeded_implied_count !== undefined && (
            <span className="text-term-dim"> · {data.exceeded_implied_count} of {data.n_quarters} past
              quarters exceeded it ({data.exceeded_implied_pct}%)</span>
          )}
        </div>
      )}

      <div className="mt-2 flex items-center justify-between text-[10px] uppercase tracking-wide text-term-dim">
        <span>Post-earnings session · oldest → newest</span>
        {imp !== undefined && reliable && <span className="text-term-accent">band = ±implied</span>}
      </div>
      <MoveBars rows={chrono} implied={reliable ? imp : undefined} />

      <div className="mt-1 flex flex-wrap gap-x-3 text-[10px] text-term-dim">
        <span><span className="tnum text-term-up">{data.up_quarters}</span> up</span>
        <span><span className="tnum text-term-down">{data.down_quarters}</span> down</span>
        <span>mean <span className="tnum text-term-text">±{data.mean_abs_move_pct}%</span></span>
        {data.unknown_timing_count > 0 && (
          <span className="text-yellow-400">{data.unknown_timing_count} ambiguous timing</span>
        )}
      </div>

      <div className="mt-2 overflow-auto">
        <table className="w-full text-[10px]">
          <thead className="sticky top-0 bg-term-panel text-term-dim">
            <tr className="text-left">
              <th className="py-0.5 font-medium">Reported</th>
              <th className="py-0.5 text-right font-medium">Move</th>
              <th className="py-0.5 pl-2 font-medium">Session used</th>
            </tr>
          </thead>
          <tbody>
            {data.history.map((r) => {
              const beat = imp !== undefined && reliable && r.abs_move_pct > imp;
              return (
                <tr key={r.date} className="border-t border-term-border/30">
                  <td className="py-0.5 tnum">{r.date}</td>
                  <td className={`py-0.5 text-right tnum font-semibold ${
                    r.move_pct >= 0 ? "text-term-up" : "text-term-down"}`}>
                    {r.move_pct >= 0 ? "+" : ""}{r.move_pct.toFixed(2)}%
                    {beat && <span className="ml-1 text-term-accent" title="exceeded the implied move">▲</span>}
                  </td>
                  <td className="py-0.5 pl-2 text-term-dim">{r.session_used}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="mt-2 text-[9px] leading-snug text-term-dim">⚠ {data.disclaimer}</div>
    </div>
  );
}
