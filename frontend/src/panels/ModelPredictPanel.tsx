import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { PanelMessage } from "../components/Panel";

const LABEL: Record<string, string> = {
  mom_21: "Mom 1M", mom_63: "Mom 3M", mom_126: "Mom 6M", mom_252: "Mom 12M",
  mom_12_1: "Mom 12-1", accel: "Accel", trend_50: "Trend 50d", trend_200: "Trend 200d",
  vol_20: "Vol 20d", vol_60: "Vol 60d", downside_vol_60: "Downside vol",
  adv_20: "Liquidity (ADV)", amihud: "Illiquidity", rev_5: "Reversal 5d", rev_21: "Reversal 1M",
  volsurge: "Vol surge", dist_high: "Dist 52w hi", beta_60: "Beta 60d", idio_vol_60: "Idio vol",
};
const lbl = (k: string) => LABEL[k] ?? k;

const bucketBg = (b: string) =>
  b === "LONG" ? "bg-term-up/15 border-term-up/40 text-term-up"
    : b === "SHORT" ? "bg-term-down/15 border-term-down/40 text-term-down"
      : "bg-yellow-500/10 border-yellow-500/30 text-yellow-400";

export function ModelPredictPanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const { data, isLoading } = useQuery({
    queryKey: ["predict2", symbol], queryFn: () => api.predict2(symbol), staleTime: 600000,
  });

  if (isLoading) return <PanelMessage>Running the factor model for {symbol}…</PanelMessage>;
  if (!data || data.error) return <PanelMessage>{data?.error ?? "No model prediction"} for {symbol}.</PanelMessage>;

  // factor profile sorted by importance so the most-weighted factors show first
  const imp = data.feature_importance ?? {};
  const factors = Object.entries(data.factor_percentiles)
    .sort((a, b) => (imp[b[0]] ?? 0) - (imp[a[0]] ?? 0));

  return (
    <div className="flex h-full flex-col overflow-auto p-2 text-xs">
      <div className="flex items-center justify-between">
        <div>
          <span className="text-sm font-bold">{symbol}</span>
          <span className="ml-2 text-[10px] text-term-dim">{data.horizon}d · as of {data.as_of}</span>
        </div>
        <div className={`rounded-md border px-3 py-1 text-right ${bucketBg(data.bucket)}`}>
          <div className="text-base font-bold leading-none">{data.bucket}</div>
          <div className="text-[10px] opacity-80">{data.percentile}th pct of universe</div>
        </div>
      </div>

      <div className="mt-2 grid grid-cols-3 gap-1.5">
        <div className="rounded border border-term-border/50 bg-term-head px-2 py-1">
          <div className="text-[9px] uppercase tracking-wide text-term-dim">Expected edge ({data.horizon}d)</div>
          <div className={`tnum text-sm font-bold ${data.expected_edge_pct >= 0 ? "text-term-up" : "text-term-down"}`}>
            {data.expected_edge_pct > 0 ? "+" : ""}{data.expected_edge_pct}%
          </div>
        </div>
        <div className="rounded border border-term-border/50 bg-term-head px-2 py-1">
          <div className="text-[9px] uppercase tracking-wide text-term-dim">Model rank IC</div>
          <div className={`tnum text-sm font-bold ${data.mean_rank_ic > 0.02 ? "text-term-up" : "text-term-text"}`}>{data.mean_rank_ic.toFixed(3)}</div>
        </div>
        <div className="rounded border border-term-border/50 bg-term-head px-2 py-1">
          <div className="text-[9px] uppercase tracking-wide text-term-dim">L/S Sharpe</div>
          <div className="tnum text-sm font-bold">{data.long_short_sharpe.toFixed(2)}</div>
        </div>
      </div>

      <div className="mt-3 text-[10px] uppercase tracking-wide text-term-dim">
        Factor profile — {symbol}'s cross-sectional percentile (ordered by model importance)
      </div>
      <div className="mt-1 space-y-0.5">
        {factors.map(([k, pct]) => (
          <div key={k} className="flex items-center gap-2 text-[10px]">
            <span className="w-24 shrink-0 text-term-dim">{lbl(k)}</span>
            <div className="relative h-2.5 flex-1 bg-term-bg">
              <div className="absolute left-1/2 top-0 h-full w-px bg-term-border" />
              <div className={`absolute top-0 h-full ${pct >= 50 ? "bg-term-up/70" : "bg-term-down/70"}`}
                style={pct >= 50
                  ? { left: "50%", width: `${(pct - 50)}%` }
                  : { left: `${pct}%`, width: `${50 - pct}%` }} />
            </div>
            <span className="tnum w-9 text-right text-term-dim">{pct}</span>
          </div>
        ))}
      </div>

      <div className="mt-2 text-[9px] leading-snug text-term-dim">
        Model: {data.model}. ⚠ {data.disclaimer}
      </div>
    </div>
  );
}
