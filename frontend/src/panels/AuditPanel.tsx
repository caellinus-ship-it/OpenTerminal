import { useQuery } from "@tanstack/react-query";
import { api, type AuditTier, type AuditCall, type AuditAttrib } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { PanelMessage } from "../components/Panel";

const SIGNAL_LABEL: Record<string, string> = {
  mom_5: "Mom 5d", mom_10: "Mom 10d", mom_21: "Mom 1M", mom_63: "Mom 3M",
  mom_126: "Mom 6M", accel: "Mom accel", trend_50: "Trend SMA50",
  trend_200: "Trend SMA200", golden: "Golden cross", meanrev: "Mean rev",
  rsi: "RSI", macd: "MACD", dist_high: "Dist 52w high", vol: "Low vol",
  volsurge: "Vol surge", rel_21: "Rel str 1M", rel_63: "Rel str 3M",
};
const lbl = (k: string) => SIGNAL_LABEL[k] ?? k;

function accCls(a: number) {
  return a >= 65 ? "text-term-up" : a >= 55 ? "text-term-accent"
    : a >= 50 ? "text-term-text" : "text-term-down";
}

function TierRow({ t, best }: { t: AuditTier; best: boolean }) {
  // bar width scaled so 40→90% maps across the track
  const w = Math.max(2, Math.min(100, (t.accuracy_pct - 40) * 2));
  return (
    <div className="flex items-center gap-2 py-0.5 text-[10px]">
      <span className="w-16 shrink-0 text-term-dim">
        {t.top_pct === 100 ? "all" : `top ${t.top_pct}%`}
      </span>
      <div className="relative h-3 flex-1 bg-term-bg">
        <div className="absolute left-1/2 top-0 h-full w-px bg-term-border/60" />
        <div className={`absolute left-0 top-0 h-full ${t.accuracy_pct >= 55 ? "bg-term-up/70" : "bg-term-down/60"}`}
          style={{ width: `${w}%` }} />
        {best && <div className="absolute right-1 top-0 text-[8px] leading-3 text-term-accent">★</div>}
      </div>
      <span className={`tnum w-10 text-right font-bold ${accCls(t.accuracy_pct)}`}>{t.accuracy_pct}%</span>
      <span className="tnum w-12 shrink-0 text-right text-term-dim">n={t.n}</span>
    </div>
  );
}

function CallRow({ c }: { c: AuditCall }) {
  const dirCls = c.direction === "UP" ? "text-term-up" : "text-term-down";
  return (
    <tr className="border-b border-term-border/20">
      <td className="py-0.5 tnum text-term-dim">{c.date}</td>
      <td className={`font-bold ${dirCls}`}>{c.direction}</td>
      <td className="tnum text-right text-term-dim">{c.signal > 0 ? "+" : ""}{c.signal}</td>
      <td className={`tnum text-right ${c.fwd_return_pct >= 0 ? "text-term-up" : "text-term-down"}`}>
        {c.fwd_return_pct > 0 ? "+" : ""}{c.fwd_return_pct}%
      </td>
      <td className="text-center">{c.correct ? <span className="text-term-up">✓</span> : <span className="text-term-down">✗</span>}</td>
      <td className="text-[9px] text-term-dim">{c.drivers.map((d) => lbl(d.name)).join(", ")}</td>
    </tr>
  );
}

function AttribRow({ a, misleading }: { a: AuditAttrib; misleading?: boolean }) {
  return (
    <div className="flex items-center justify-between py-0.5 text-[10px]">
      <span className={misleading ? "text-term-down" : "text-term-up"}>
        {misleading ? "✗" : "✓"} {lbl(a.name)}
      </span>
      <span className={`tnum ${a.net_help >= 0 ? "text-term-up" : "text-term-down"}`}>
        {a.net_help >= 0 ? "+" : ""}{a.net_help.toFixed(3)}
      </span>
    </div>
  );
}

export function AuditPanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const { data, isLoading } = useQuery({
    queryKey: ["audit", symbol], queryFn: () => api.audit(symbol), staleTime: 600000,
  });

  if (isLoading) return <PanelMessage>Auditing every past call for {symbol}… (walk-forward, a few seconds)</PanelMessage>;
  if (!data || data.error) return <PanelMessage>{data?.error ?? "No audit"} for {symbol}.</PanelMessage>;

  return (
    <div className="flex h-full flex-col overflow-auto p-2 text-xs">
      <div className="flex items-baseline justify-between">
        <span className="text-sm font-bold">{symbol}</span>
        <span className="text-[10px] text-term-dim">
          {data.n_events} OOS calls · {data.horizon}d horizon
        </span>
      </div>
      <div className="mt-1 rounded border border-term-border/50 bg-term-head px-2 py-1 text-[10px] leading-snug">
        {data.verdict}
      </div>

      <div className="mt-3 text-[10px] uppercase tracking-wide text-term-dim">
        Accuracy vs selectivity — act only on the strongest X% of signals
      </div>
      <div className="mt-1">
        {data.tiers.map((t) => (
          <TierRow key={t.top_pct} t={t} best={t.top_pct === data.best_tier.top_pct} />
        ))}
      </div>
      <div className="mt-0.5 text-[9px] text-term-dim">
        ★ best honest tier. Line = 50% coin flip. Fewer signals = higher accuracy, but rarer trades.
      </div>

      <div className="mt-3 text-[10px] uppercase tracking-wide text-term-dim">
        Strongest past calls — and what actually happened next
      </div>
      <table className="mt-1 w-full text-[10px]">
        <thead className="text-term-dim">
          <tr className="text-left">
            <th>Date</th><th>Call</th><th className="text-right">Sig</th>
            <th className="text-right">Fwd</th><th className="text-center">Hit</th><th>Drivers</th>
          </tr>
        </thead>
        <tbody>{data.strongest_calls.map((c) => <CallRow key={c.date} c={c} />)}</tbody>
      </table>

      <div className="mt-3 grid grid-cols-2 gap-3">
        <div>
          <div className="text-[10px] uppercase tracking-wide text-term-dim">Signals that helped</div>
          {data.helpful_signals.map((a) => <AttribRow key={a.name} a={a} />)}
        </div>
        <div>
          <div className="text-[10px] uppercase tracking-wide text-term-dim">Signals that misled</div>
          {data.misleading_signals.length
            ? data.misleading_signals.map((a) => <AttribRow key={a.name} a={a} misleading />)
            : <div className="py-0.5 text-[10px] text-term-dim">none net-negative</div>}
        </div>
      </div>
      {data.dropped_features.length > 0 && (
        <div className="mt-1 text-[9px] text-term-dim">
          Dropped (net-misleading across universe): {data.dropped_features.join(", ")}
        </div>
      )}

      <div className="mt-2 text-[9px] leading-snug text-term-dim">⚠ {data.disclaimer}</div>
    </div>
  );
}
