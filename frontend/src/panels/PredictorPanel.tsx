import { useQuery } from "@tanstack/react-query";
import { api, type HorizonCall } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { fmtPrice, fmtPct } from "../lib/format";
import { PanelMessage } from "../components/Panel";

const SIGNAL_LABEL: Record<string, string> = {
  mom_5: "Momentum 5d", mom_10: "Momentum 10d", mom_21: "Momentum 1M",
  mom_63: "Momentum 3M", mom_126: "Momentum 6M", accel: "Momentum accel",
  trend_50: "Trend vs SMA50", trend_200: "Trend vs SMA200", golden: "Golden cross",
  meanrev: "Mean reversion", rsi: "RSI", macd: "MACD", dist_high: "Dist from 52w high",
  vol: "Low volatility", volsurge: "Volume surge", rel_21: "Rel strength 1M", rel_63: "Rel strength 3M",
};

const dirCls = (d: string) => d === "BULLISH" ? "text-term-up" : d === "BEARISH" ? "text-term-down" : "text-yellow-400";
const dirBg = (d: string) => d === "BULLISH" ? "bg-term-up/15 border-term-up/40 text-term-up"
  : d === "BEARISH" ? "bg-term-down/15 border-term-down/40 text-term-down"
  : "bg-yellow-500/10 border-yellow-500/30 text-yellow-400";

function AccBadge({ acc }: { acc: number }) {
  const cls = acc >= 70 ? "text-term-up" : acc >= 60 ? "text-term-accent" : acc >= 52 ? "text-term-text" : "text-term-dim";
  return <span className={`tnum font-bold ${cls}`}>{acc}%</span>;
}

function CallCard({ title, c }: { title: string; c: HorizonCall | null | undefined }) {
  if (!c) return <div className="flex-1 rounded border border-term-border/50 bg-term-head p-2 text-center text-[10px] text-term-dim">{title}: n/a</div>;
  return (
    <div className="flex-1 rounded border border-term-border/50 bg-term-head p-2">
      <div className="flex items-center justify-between">
        <span className="text-[10px] uppercase tracking-wide text-term-dim">{title} · {c.horizon_days}d</span>
        <span className={`rounded border px-1.5 py-0.5 text-[10px] font-bold ${dirBg(c.direction)}`}>{c.direction}</span>
      </div>
      <div className="mt-1 flex items-baseline justify-between">
        <span className="text-[9px] text-term-dim">accuracy now</span>
        <span><AccBadge acc={c.accuracy_pct} /> <span className="text-[9px] text-term-dim">({c.conviction})</span></span>
      </div>
      <div className="mt-0.5 flex items-baseline justify-between text-[9px] text-term-dim">
        <span>best-tier (strong signals)</span><span className="tnum text-term-up">{c.best_tier_accuracy_pct}%</span>
      </div>
      <div className="flex items-baseline justify-between text-[9px] text-term-dim">
        <span>baseline hit · spread</span><span className="tnum">{c.oos_hit_rate_pct}% · {c.quintile_spread_pct}%</span>
      </div>
    </div>
  );
}

function SignalBar({ label, value }: { label: string; value: number }) {
  const pct = Math.min(Math.abs(value) * 400, 50);
  return (
    <div className="flex items-center gap-2 py-0.5 text-[10px]">
      <span className="w-28 shrink-0 text-term-dim">{label}</span>
      <div className="relative h-2.5 flex-1 bg-term-bg">
        <div className="absolute left-1/2 top-0 h-full w-px bg-term-border" />
        <div className={`absolute top-0 h-full ${value >= 0 ? "bg-term-up" : "bg-term-down"}`}
          style={{ left: value >= 0 ? "50%" : `${50 - pct}%`, width: `${pct}%` }} />
      </div>
    </div>
  );
}

// Live headline sentiment. Kept visually separate from the model's signal
// breakdown above it, and labelled "not backtested", because free RSS feeds
// have no historical archive to walk-forward validate against — it must not
// read as another scored factor. Fetched on its own query (not folded into
// the hour-cached predict payload) so it stays live.
function SentimentSection({ symbol }: { symbol: string }) {
  const { data: s } = useQuery({
    queryKey: ["newsSentiment", symbol],
    queryFn: () => api.newsSentiment(symbol),
    staleTime: 120000, retry: false,
  });
  if (!s) return null;
  const cls = s.bucket === "bullish" ? "text-term-up"
    : s.bucket === "bearish" ? "text-term-down" : "text-term-dim";
  return (
    <>
      <div className="mt-3 flex items-baseline justify-between">
        <span className="text-[10px] uppercase tracking-wide text-term-dim">
          News sentiment · live
        </span>
        <span className="rounded border border-term-border/60 px-1 text-[9px] text-term-dim">
          not backtested
        </span>
      </div>
      {s.n_articles === 0 ? (
        <div className="mt-1 text-[10px] text-term-dim">
          No scored headlines mentioning {symbol} in the current feed.
        </div>
      ) : (
        <>
          <div className="mt-1 flex items-baseline gap-3">
            <span className={`text-sm font-bold ${cls}`}>{s.bucket.toUpperCase()}</span>
            <span className="tnum text-[11px] text-term-dim">
              score {s.score! > 0 ? "+" : ""}{s.score}
            </span>
            <span className="text-[10px] text-term-dim">
              {s.n_articles} article{s.n_articles === 1 ? "" : "s"} ·{" "}
              <span className="text-term-up">{s.bullish}▲</span>{" "}
              <span className="text-term-down">{s.bearish}▼</span>{" "}
              <span>{s.neutral}–</span>
            </span>
          </div>
          <div className="mt-1 space-y-0.5">
            {s.headlines.slice(0, 4).map((h) => (
              <a key={h.url} href={h.url} target="_blank" rel="noopener noreferrer"
                 className="flex items-start gap-2 text-[10px] leading-snug hover:text-term-accent">
                <span className={`tnum shrink-0 ${h.sentiment > 0 ? "text-term-up"
                  : h.sentiment < 0 ? "text-term-down" : "text-term-dim"}`}>
                  {h.sentiment > 0 ? "+" : ""}{h.sentiment.toFixed(2)}
                </span>
                <span className="truncate text-term-dim">{h.title}</span>
              </a>
            ))}
          </div>
        </>
      )}
    </>
  );
}

export function PredictorPanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const { data, isLoading } = useQuery({ queryKey: ["predict", symbol], queryFn: () => api.predict(symbol), staleTime: 600000 });

  if (isLoading) return <PanelMessage>Walk-forward backtesting {symbol}… (takes a few seconds)</PanelMessage>;
  if (!data || data.error) return <PanelMessage>{data?.error ?? "No prediction"} for {symbol}.</PanelMessage>;

  const headSignals = Object.entries(data.signals ?? {}).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));

  return (
    <div className="flex h-full flex-col overflow-auto p-2 text-xs">
      <div className="flex items-center justify-between">
        <div>
          <span className="text-sm font-bold">{symbol}</span>
          <span className="ml-2 text-term-dim">spot {fmtPrice(data.price)} · vol {data.annualized_vol_pct}%</span>
        </div>
        <div className={`rounded-md border px-3 py-1 text-right ${dirBg(data.verdict)}`}>
          <div className="text-base font-bold leading-none">{data.verdict}</div>
          <div className="text-[10px] opacity-80">{data.accuracy_pct}% accuracy · {data.conviction}</div>
        </div>
      </div>

      <div className="mt-2 flex gap-2">
        <CallCard title="Short-term" c={data.short_term} />
        <CallCard title="Long-term" c={data.long_term} />
      </div>

      <div className="mt-3 text-[10px] uppercase tracking-wide text-term-dim">Signal breakdown · {data.horizon_days}d model (bull ▸ / ◂ bear)</div>
      <div className="mt-1">
        {headSignals.map(([k, v]) => <SignalBar key={k} label={SIGNAL_LABEL[k] ?? k} value={v} />)}
      </div>

      <div className="mt-3 text-[10px] uppercase tracking-wide text-term-dim">Monte Carlo projection</div>
      <table className="mt-1 w-full text-[11px]">
        <thead className="text-term-dim"><tr><th className="text-left">Horizon</th><th className="text-right">P10</th><th className="text-right">Expected</th><th className="text-right">P90</th><th className="text-right">Prob ↑</th></tr></thead>
        <tbody>
          {data.projections.map((p) => {
            const ret = (p.expected / data.price - 1) * 100;
            return (
              <tr key={p.horizon_days} className="border-b border-term-border/30">
                <td className="py-1 font-semibold">{p.horizon_days}d</td>
                <td className="tnum text-right text-term-down">{fmtPrice(p.p10)}</td>
                <td className="tnum text-right">{fmtPrice(p.expected)} <span className={ret >= 0 ? "text-term-up" : "text-term-down"}>({fmtPct(ret)})</span></td>
                <td className="tnum text-right text-term-up">{fmtPrice(p.p90)}</td>
                <td className={`tnum text-right ${p.prob_up >= 50 ? "text-term-up" : "text-term-down"}`}>{p.prob_up}%</td>
              </tr>
            );
          })}
        </tbody>
      </table>

      <SentimentSection symbol={symbol} />

      <div className="mt-2 text-[9px] leading-snug text-term-dim">⚠ {data.disclaimer}</div>
    </div>
  );
}
