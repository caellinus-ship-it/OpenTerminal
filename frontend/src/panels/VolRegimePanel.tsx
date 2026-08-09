import { useQuery } from "@tanstack/react-query";
import { api, type VolRegimePoint } from "../lib/api";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { PanelMessage } from "../components/Panel";

// Sparkline over the ratio series with the 1.0 inversion line marked. Inline
// SVG rather than lightweight-charts: this is one short series and a threshold,
// and a full chart engine would be more machinery than the picture needs.
function RatioSpark({ series }: { series: VolRegimePoint[] }) {
  if (series.length < 2) return null;
  const W = 100, H = 34;
  const rs = series.map((p) => p.ratio);
  const lo = Math.min(...rs, 0.95);
  const hi = Math.max(...rs, 1.05);
  const x = (i: number) => (i / (series.length - 1)) * W;
  const y = (v: number) => H - ((v - lo) / (hi - lo)) * H;
  const path = series
    .map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(2)},${y(p.ratio).toFixed(2)}`)
    .join("");
  const oneY = y(1.0);

  return (
    <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none"
         className="h-16 w-full" role="img"
         aria-label="VIX to VIX3M ratio history with the 1.0 inversion threshold">
      {/* shade the stressed zone above 1.0 so inversions read at a glance */}
      {oneY > 0 && <rect x="0" y="0" width={W} height={Math.max(0, oneY)}
                         fill="rgba(234,57,67,0.10)" />}
      <line x1="0" x2={W} y1={oneY} y2={oneY}
            stroke="#ea3943" strokeWidth="0.4" strokeDasharray="2 2" />
      <path d={path} fill="none" stroke="#f5a623" strokeWidth="0.8"
            vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

export function VolRegimePanel() {
  const { data, isLoading } = useQuery({
    queryKey: ["volRegime"],
    queryFn: () => api.volRegime(),
    staleTime: 900000,
  });

  if (isLoading) return <PanelMessage>Loading VIX term structure…</PanelMessage>;
  if (!data || data.error) return <PanelMessage>{data?.error ?? "No VIX data available."}</PanelMessage>;

  const stressed = data.stressed;
  const inverted90 = data.days_inverted_last_90;

  return (
    <div className="flex h-full flex-col overflow-auto p-2 text-xs">
      <div className="flex items-center justify-between">
        <div>
          <span className="text-sm font-bold">Vol Regime</span>
          <span className="ml-2 text-[10px] text-term-dim">VIX / VIX3M term structure</span>
        </div>
        <FreshnessBadge f="EOD" src="yfinance ^VIX / ^VIX3M" />
      </div>

      {/* The ratio can lag spot VIX by weeks — yfinance's ^VIX3M feed is sparse.
          Say which day this describes rather than implying it is current. */}
      {data.is_stale && (
        <div className="mt-2 rounded border border-yellow-500/40 bg-yellow-500/10 px-2 py-1 text-[10px] leading-snug text-yellow-400">
          <span className="font-bold">Stale — as of {data.as_of}</span> ({data.stale_days} days
          behind). yfinance's ^VIX3M feed lags; spot VIX is current to {data.vix_as_of}.
          This describes that session, not today.
        </div>
      )}

      <div className={`mt-2 rounded border px-2 py-1.5 ${stressed
        ? "border-term-down/40 bg-term-down/10" : "border-term-up/40 bg-term-up/10"}`}>
        <div className="flex items-baseline justify-between">
          <span className={`text-sm font-bold uppercase ${stressed ? "text-term-down" : "text-term-up"}`}>
            {data.regime}
          </span>
          <span className="tnum text-sm font-bold">{data.ratio.toFixed(3)}</span>
        </div>
        <div className="mt-0.5 text-[10px] leading-snug text-term-dim">
          {stressed
            ? "Near-term vol above 3-month — the market is paying up for immediate protection. Historically clusters around drawdowns."
            : "Near-term vol below 3-month — the normal, calm state."}
        </div>
      </div>

      <div className="mt-2 grid grid-cols-3 gap-1.5">
        <div className="rounded border border-term-border/50 bg-term-head px-2 py-1">
          <div className="text-[9px] uppercase tracking-wide text-term-dim">VIX (30d)</div>
          <div className="tnum text-sm font-bold">{data.vix.toFixed(2)}</div>
        </div>
        <div className="rounded border border-term-border/50 bg-term-head px-2 py-1">
          <div className="text-[9px] uppercase tracking-wide text-term-dim">VIX3M (93d)</div>
          <div className="tnum text-sm font-bold">{data.vix3m.toFixed(2)}</div>
        </div>
        <div className="rounded border border-term-border/50 bg-term-head px-2 py-1">
          <div className="text-[9px] uppercase tracking-wide text-term-dim">Ratio %ile</div>
          <div className="tnum text-sm font-bold text-term-accent">{data.ratio_percentile}</div>
        </div>
      </div>

      <div className="mt-2 text-[10px] uppercase tracking-wide text-term-dim">
        Ratio history · {data.window} · red zone = inverted
      </div>
      <RatioSpark series={data.series} />

      <div className="mt-1 flex flex-wrap gap-x-4 gap-y-0.5 text-[10px] text-term-dim">
        <span>
          inverted <span className={`tnum ${inverted90 > 0 ? "text-term-down" : "text-term-text"}`}>
            {inverted90}
          </span> of last 90 sessions
        </span>
        <span>
          <span className="tnum text-term-text">{data.pct_of_window_inverted}%</span> of the {data.window} window
        </span>
      </div>

      <div className="mt-2 text-[9px] leading-snug text-term-dim">⚠ {data.disclaimer}</div>
    </div>
  );
}
