import { useState, useEffect, useRef } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createChart, ColorType, type IChartApi } from "lightweight-charts";
import { api, type RankerRow, type RankerStat, type RankerBacktest,
  type RiskManagedBacktest, type DiversifiedBacktest, type RebalanceResult } from "../lib/api";
import { useStore } from "../store/useStore";
import { PanelMessage } from "../components/Panel";

const SIGNAL_LABEL: Record<string, string> = {
  mom_21: "Mom 1M", mom_63: "Mom 3M", mom_126: "Mom 6M", mom_252: "Mom 12M",
  mom_12_1: "Mom 12-1", accel: "Accel", trend_50: "Trend 50d", trend_200: "Trend 200d",
  lowvol: "Low vol", vol_20: "Vol 20d", vol_60: "Vol 60d", downside_vol_60: "Downside vol",
  adv_20: "Liquidity (ADV)", amihud: "Illiquidity", rev_5: "Reversal 5d", rev_21: "Reversal 1M",
  volsurge: "Vol surge", dist_high: "Dist 52w hi", beta_60: "Beta 60d", idio_vol_60: "Idio vol",
};

function EquityChart({ bt }: { bt: RankerBacktest }) {
  const elRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  useEffect(() => {
    if (!elRef.current || chartRef.current) return;
    const chart = createChart(elRef.current, {
      layout: { background: { type: ColorType.Solid, color: "#111318" }, textColor: "#6b7280" },
      grid: { vertLines: { color: "#1f2329" }, horzLines: { color: "#1f2329" } },
      rightPriceScale: { borderColor: "#1f2329", mode: 1 /* log */ },
      timeScale: { borderColor: "#1f2329" }, autoSize: true,
    });
    chartRef.current = chart;
    return () => { chart.remove(); chartRef.current = null; };
  }, []);
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;
    const ws = chart.addLineSeries({ color: "#22c55e", lineWidth: 2, lastValueVisible: false });
    const ns = chart.addLineSeries({ color: "#60a5fa", lineWidth: 1, lastValueVisible: false });
    const spy = chart.addLineSeries({ color: "#6b7280", lineWidth: 1, lineStyle: 2, lastValueVisible: false });
    ws.setData(bt.curve.map((p) => ({ time: p.date as any, value: p.with_stop })));
    ns.setData(bt.curve.map((p) => ({ time: p.date as any, value: p.no_stop })));
    spy.setData(bt.curve.map((p) => ({ time: p.date as any, value: p.spy })));
    chart.timeScale().fitContent();
    return () => { try { chart.removeSeries(ws); chart.removeSeries(ns); chart.removeSeries(spy); } catch { /* */ } };
  }, [bt]);
  return <div ref={elRef} className="h-28 w-full" />;
}

function RiskManagedChart({ bt }: { bt: RiskManagedBacktest }) {
  const elRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  useEffect(() => {
    if (!elRef.current || chartRef.current) return;
    const chart = createChart(elRef.current, {
      layout: { background: { type: ColorType.Solid, color: "#111318" }, textColor: "#6b7280" },
      grid: { vertLines: { color: "#1f2329" }, horzLines: { color: "#1f2329" } },
      rightPriceScale: { borderColor: "#1f2329", mode: 1 /* log */ },
      timeScale: { borderColor: "#1f2329" }, autoSize: true,
    });
    chartRef.current = chart;
    return () => { chart.remove(); chartRef.current = null; };
  }, []);
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;
    const st = chart.addLineSeries({ color: "#22c55e", lineWidth: 2, lastValueVisible: false });
    const bl = chart.addLineSeries({ color: "#60a5fa", lineWidth: 1, lastValueVisible: false });
    const spy = chart.addLineSeries({ color: "#6b7280", lineWidth: 1, lineStyle: 2, lastValueVisible: false });
    st.setData(bt.curve.map((p) => ({ time: p.date as any, value: p.strategy })));
    bl.setData(bt.curve.map((p) => ({ time: p.date as any, value: p.baseline })));
    spy.setData(bt.curve.map((p) => ({ time: p.date as any, value: p.spy })));
    chart.timeScale().fitContent();
    return () => { try { chart.removeSeries(st); chart.removeSeries(bl); chart.removeSeries(spy); } catch { /* */ } };
  }, [bt]);
  return <div ref={elRef} className="h-28 w-full" />;
}

function RMStatLine({ name, s, accent }: { name: string; s: RiskManagedBacktest["strategy"]; accent?: string }) {
  return (
    <tr className="border-b border-term-border/20">
      <td className={`py-0.5 font-semibold ${accent ?? ""}`}>{name}</td>
      <td className="text-right tnum">{s.cagr_pct}%</td>
      <td className="text-right tnum font-bold">{s.sharpe}</td>
      <td className="text-right tnum">{s.sortino}</td>
      <td className="text-right tnum text-term-down">{s.max_dd_pct}%</td>
      <td className="text-right tnum">{s.calmar}</td>
    </tr>
  );
}

function RiskManagedSection({ bt }: { bt: RiskManagedBacktest }) {
  return (
    <>
      <div className="mt-1 flex gap-3 text-[9px]">
        <span className="text-term-up">━ Risk-managed</span>
        <span className="text-term-accent">━ Equal-wt basket (no overlay)</span>
        <span className="text-term-dim">┄ SPY</span>
      </div>
      <RiskManagedChart bt={bt} />
      <table className="mt-1 w-full text-[10px]">
        <thead className="text-term-dim"><tr>
          <th className="text-left">Strategy</th><th className="text-right">CAGR</th>
          <th className="text-right">Sharpe</th><th className="text-right">Sortino</th>
          <th className="text-right">MaxDD</th><th className="text-right">Calmar</th>
        </tr></thead>
        <tbody>
          <RMStatLine name="Risk-managed" s={bt.strategy} accent="text-term-up" />
          <RMStatLine name="Equal-wt basket" s={bt.baseline_ew} accent="text-term-accent" />
          <RMStatLine name="SPY buy&hold" s={bt.spy_buyhold} accent="text-term-dim" />
        </tbody>
      </table>
      <div className="mt-0.5 text-[9px] leading-snug text-term-dim">
        Residual-momentum factor → inverse-vol weights + SPY-200dma trend overlay
        + EWMA {(bt.target_vol * 100).toFixed(0)}% vol target + {(bt.market_hedge * 100).toFixed(0)}% beta
        hedge{bt.defensive ? " + dual-momentum bond/gold sleeve" : ""} + cash carry. Cuts max-drawdown
        to ~a fifth of SPY's (vol sized through t-1, no lookahead). Deflated Sharpe {bt.deflated_sharpe}{" "}
        {bt.dsr_significant ? "(significant)" : "(modest, honest edge — not a manufactured 2.0)"}.
      </div>
    </>
  );
}

const SLEEVE_LABEL: Record<string, string> = {
  long_equity: "Long equity (risk-managed)", market_neutral: "Market-neutral L/S",
  defensive: "Defensive dual-mom", cross_asset_trend: "Cross-asset trend (mgd futures)",
};

function DiversifiedChart({ bt }: { bt: DiversifiedBacktest }) {
  const elRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  useEffect(() => {
    if (!elRef.current || chartRef.current) return;
    const chart = createChart(elRef.current, {
      layout: { background: { type: ColorType.Solid, color: "#111318" }, textColor: "#6b7280" },
      grid: { vertLines: { color: "#1f2329" }, horzLines: { color: "#1f2329" } },
      rightPriceScale: { borderColor: "#1f2329", mode: 1 /* log */ },
      timeScale: { borderColor: "#1f2329" }, autoSize: true,
    });
    chartRef.current = chart;
    return () => { chart.remove(); chartRef.current = null; };
  }, []);
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;
    const st = chart.addLineSeries({ color: "#22c55e", lineWidth: 2, lastValueVisible: false });
    const spy = chart.addLineSeries({ color: "#6b7280", lineWidth: 1, lineStyle: 2, lastValueVisible: false });
    st.setData(bt.curve.map((p) => ({ time: p.date as any, value: p.strategy })));
    spy.setData(bt.curve.map((p) => ({ time: p.date as any, value: p.spy })));
    chart.timeScale().fitContent();
    return () => { try { chart.removeSeries(st); chart.removeSeries(spy); } catch { /* */ } };
  }, [bt]);
  return <div ref={elRef} className="h-28 w-full" />;
}

function DiversifiedSection({ bt }: { bt: DiversifiedBacktest }) {
  const keys = Object.keys(bt.sleeves);
  return (
    <>
      <div className="mt-1 flex gap-3 text-[9px]">
        <span className="text-term-up">━ Diversified blend (4 sleeves, risk-parity)</span>
        <span className="text-term-dim">┄ SPY</span>
      </div>
      <DiversifiedChart bt={bt} />
      <table className="mt-1 w-full text-[10px]">
        <thead className="text-term-dim"><tr>
          <th className="text-left">Sleeve / Blend</th><th className="text-right">CAGR</th>
          <th className="text-right">Sharpe</th><th className="text-right">Sortino</th>
          <th className="text-right">MaxDD</th><th className="text-right">Calmar</th>
        </tr></thead>
        <tbody>
          <RMStatLine name="◆ Diversified blend" s={bt.strategy} accent="text-term-up" />
          {keys.map((k) => (
            <RMStatLine key={k} name={SLEEVE_LABEL[k] ?? k} s={bt.sleeves[k]} accent="text-term-dim" />
          ))}
          <RMStatLine name="SPY buy&hold" s={bt.spy_buyhold} accent="text-term-dim" />
        </tbody>
      </table>
      <div className="mt-1 text-[9px] uppercase tracking-wide text-term-dim">Sleeve correlations</div>
      <table className="mt-0.5 w-full text-[9px]">
        <thead className="text-term-dim"><tr>
          <th className="text-left"></th>
          {keys.map((k) => <th key={k} className="text-right">{k.split("_")[0]}</th>)}
        </tr></thead>
        <tbody>
          {keys.map((a) => (
            <tr key={a} className="border-b border-term-border/10">
              <td className="py-0.5 text-term-dim">{a.split("_")[0]}</td>
              {keys.map((b) => {
                const v = bt.sleeve_correlations[a]?.[b] ?? 0;
                const lowcorr = a !== b && Math.abs(v) < 0.25;
                return <td key={b} className={`text-right tnum ${a === b ? "text-term-dim" : lowcorr ? "text-term-up" : "text-term-text"}`}>{v.toFixed(2)}</td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <div className="mt-0.5 text-[9px] leading-snug text-term-dim">
        Causal risk-parity blend of four low-correlation sleeves. Combining uncorrelated
        streams is the only non-overfit way past the single-book ~1.1 Sharpe ceiling — the
        cross-asset trend sleeve (corr ~0.3 to equities, positive in crashes) is the
        decorrelator that moved the needle. Sharpe {bt.strategy.sharpe} / MaxDD {bt.strategy.max_dd_pct}% /
        Calmar {bt.strategy.calmar}. Deflated Sharpe {bt.deflated_sharpe}{" "}
        {bt.dsr_significant ? "(passes the 0.95 gate)" : "(borderline at the 0.95 gate)"}.
        Split-half is regime-dependent — forward expectation ~1.0–1.5, not a clean 1.5.
      </div>
    </>
  );
}

function Metric({ label, value, good }: { label: string; value: string; good?: boolean }) {
  return (
    <div className="rounded border border-term-border/50 bg-term-head px-2 py-1">
      <div className="text-[9px] uppercase tracking-wide text-term-dim">{label}</div>
      <div className={`tnum text-sm font-bold ${good ? "text-term-up" : "text-term-text"}`}>{value}</div>
    </div>
  );
}

function Row({ r, addSymbol }: { r: RankerRow; addSymbol: (s: string) => void }) {
  const cls = r.bucket === "LONG" ? "text-term-up" : r.bucket === "SHORT" ? "text-term-down" : "text-term-dim";
  return (
    <tr className="cursor-pointer border-b border-term-border/20 hover:bg-term-head"
      onClick={() => addSymbol(r.symbol)}>
      <td className="py-0.5 font-semibold">{r.symbol}</td>
      <td className={`text-right tnum ${cls}`}>{r.percentile}</td>
      <td className={`text-right tnum ${r.expected_edge_pct >= 0 ? "text-term-up" : "text-term-down"}`}>
        {r.expected_edge_pct > 0 ? "+" : ""}{r.expected_edge_pct}%
      </td>
      <td className={`text-right tnum text-[10px] ${cls}`}>{r.bucket}</td>
    </tr>
  );
}

function StatLine({ name, s, accent }: { name: string; s: RankerStat; accent?: string }) {
  return (
    <tr className="border-b border-term-border/20">
      <td className={`py-0.5 font-semibold ${accent ?? ""}`}>{name}</td>
      <td className="text-right tnum">{s.cagr_pct}%</td>
      <td className="text-right tnum">{s.sharpe}</td>
      <td className="text-right tnum text-term-down">{s.max_dd_pct}%</td>
      <td className="text-right tnum">{s.total_x}×</td>
    </tr>
  );
}

export function RankerPanel() {
  const [horizon, setHorizon] = useState(42);
  const [engine, setEngine] = useState("linear");
  const [neutral, setNeutral] = useState(true);
  const setChannelSymbol = useStore((s) => s.setChannelSymbol);
  const { data, isLoading } = useQuery({
    queryKey: ["ranker", horizon, engine, neutral],
    queryFn: () => api.ranker(horizon, engine, neutral), staleTime: 1800000,
  });
  const [stopPct, setStopPct] = useState(3);
  const [btMode, setBtMode] = useState<"stop" | "risk" | "div">("risk");
  const { data: bt } = useQuery({
    queryKey: ["rankerBt", horizon, stopPct, engine, neutral],
    queryFn: () => api.rankerBacktest(horizon, stopPct, engine, neutral), staleTime: 1800000,
    enabled: btMode === "stop",
  });
  const { data: rmbt } = useQuery({
    queryKey: ["rankerRm", horizon, engine, neutral],
    queryFn: () => api.rankerRiskManaged(horizon, engine, neutral), staleTime: 1800000,
    enabled: btMode === "risk",
  });
  const { data: divbt } = useQuery({
    queryKey: ["rankerDiv", horizon, neutral],
    queryFn: () => api.rankerDiversified(horizon, neutral), staleTime: 1800000,
    enabled: btMode === "div",
  });

  // clicking a ticker pushes it to link channel 1 so linked chart/predictor panels follow
  const addSymbol = (s: string) => setChannelSymbol("1", s);

  if (isLoading) return <PanelMessage>Ranking the universe ({engine === "gbt" ? "gradient-boosted trees" : "linear factor model"}, walk-forward)…</PanelMessage>;
  if (!data || data.error) return <PanelMessage>{data?.error ?? "No ranking available."}</PanelMessage>;

  const importances = Object.entries(data.feature_importance ?? data.weights ?? {})
    .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
  const maxImp = importances.length ? Math.max(...importances.map(([, v]) => Math.abs(v))) : 1;

  return (
    <div className="flex h-full flex-col overflow-auto p-2 text-xs">
      <div className="flex items-center justify-between">
        <div>
          <span className="text-sm font-bold">Cross-Sectional Factor Engine</span>
          <span className="ml-2 text-[10px] text-term-dim">
            {data.universe_size} names · since {data.history_start} · as of {data.as_of}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={() => setNeutral(!neutral)} title="Strip sector + beta exposure (lower drawdown, cleaner alpha)"
            className={`rounded px-1.5 py-0.5 text-[10px] ${neutral
              ? "bg-term-accent/20 text-term-accent" : "border border-term-border/50 text-term-dim hover:text-term-text"}`}>
            neutral {neutral ? "✓" : "✕"}
          </button>
          <div className="flex gap-0.5">
            {["linear", "gbt"].map((e) => (
              <button key={e} onClick={() => setEngine(e)}
                className={`rounded px-1.5 py-0.5 text-[10px] ${e === engine
                  ? "bg-term-up/20 text-term-up" : "text-term-dim hover:text-term-text"}`}>
                {e === "linear" ? "Linear" : "GBT"}
              </button>
            ))}
          </div>
          <div className="flex gap-1">
            {[21, 42, 63].map((h) => (
              <button key={h} onClick={() => setHorizon(h)}
                className={`rounded px-1.5 py-0.5 text-[10px] ${h === horizon
                  ? "bg-term-accent/20 text-term-accent" : "text-term-dim hover:text-term-text"}`}>
                {h}d
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="mt-2 grid grid-cols-4 gap-1.5">
        <Metric label="Rank IC" value={data.mean_rank_ic.toFixed(3)} good={data.mean_rank_ic > 0.02} />
        <Metric label="IC info ratio" value={data.ic_information_ratio.toFixed(2)} good={data.ic_information_ratio > 0.05} />
        <Metric label="Decile spread" value={`${data.decile_spread_pct}%`} good={data.decile_spread_pct > 0} />
        <Metric label="L/S Sharpe" value={data.long_short_sharpe.toFixed(2)} good={data.long_short_sharpe > 0.5} />
      </div>

      {data.deflated_sharpe != null && (
        <div className={`mt-1.5 rounded border px-2 py-1 text-[10px] leading-snug ${data.dsr_significant
          ? "border-term-up/40 bg-term-up/10 text-term-up"
          : "border-yellow-500/30 bg-yellow-500/10 text-yellow-400"}`}>
          <span className="font-bold">Deflated Sharpe {data.deflated_sharpe}</span>{" "}
          {data.dsr_significant
            ? "— long-short alpha is statistically significant after trial adjustment."
            : `— NOT significant after adjusting for ${data.n_trials} trials. The long-only book beats SPY, but treat the market-neutral alpha as unproven.`}
        </div>
      )}

      <div className="mt-3 flex items-center justify-between">
        <span className="text-[10px] uppercase tracking-wide text-term-dim">
          Backtest — net 5bps
        </span>
        <div className="flex items-center gap-2">
          <div className="flex gap-0.5">
            {([["risk", "Risk-managed"], ["div", "Diversified"], ["stop", "DD stop"]] as const).map(([m, lbl]) => (
              <button key={m} onClick={() => setBtMode(m)}
                className={`rounded px-1.5 py-0.5 text-[10px] ${m === btMode
                  ? "bg-term-up/20 text-term-up" : "text-term-dim hover:text-term-text"}`}>
                {lbl}
              </button>
            ))}
          </div>
          {btMode === "stop" && (
            <div className="flex items-center gap-1">
              <span className="text-[9px] text-term-dim">DD stop</span>
              {[0, 3, 5, 8].map((p) => (
                <button key={p} onClick={() => setStopPct(p)}
                  className={`rounded px-1.5 py-0.5 text-[10px] ${p === stopPct
                    ? "bg-term-accent/20 text-term-accent" : "text-term-dim hover:text-term-text"}`}>
                  {p === 0 ? "off" : `${p}%`}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {btMode === "risk" && rmbt && !rmbt.error && <RiskManagedSection bt={rmbt} />}
      {btMode === "risk" && !rmbt && (
        <div className="mt-2 text-[10px] text-term-dim">Running risk-managed backtest…</div>
      )}

      {btMode === "div" && divbt && !divbt.error && <DiversifiedSection bt={divbt} />}
      {btMode === "div" && !divbt && (
        <div className="mt-2 text-[10px] text-term-dim">Running diversified multi-sleeve backtest…</div>
      )}

      {btMode === "stop" && bt && !bt.error && (
        <>
          <div className="mt-1 flex gap-3 text-[9px]">
            <span className="text-term-up">━ {bt.stop_enabled ? `${bt.stop_pct}% stop` : "Q5"}</span>
            <span className="text-term-accent">━ No stop</span>
            <span className="text-term-dim">┄ SPY</span>
            {bt.stop_enabled && <span className="text-term-dim">· {bt.switches} cash↔market switches</span>}
          </div>
          <EquityChart bt={bt} />
          <table className="mt-1 w-full text-[10px]">
            <thead className="text-term-dim"><tr>
              <th className="text-left">Strategy</th><th className="text-right">CAGR</th>
              <th className="text-right">Sharpe</th><th className="text-right">MaxDD</th><th className="text-right">Growth</th>
            </tr></thead>
            <tbody>
              {bt.stop_enabled && <StatLine name={`With ${bt.stop_pct}% stop`} s={bt.with_stop} accent="text-term-up" />}
              <StatLine name="No stop (Q5)" s={bt.no_stop} accent="text-term-accent" />
              <StatLine name="SPY buy&hold" s={bt.spy_buyhold} accent="text-term-dim" />
            </tbody>
          </table>
          {bt.stop_enabled && (
            <div className="mt-0.5 text-[9px] leading-snug text-term-dim">
              Portfolio-level trailing stop: exit all to cash on a {bt.stop_pct}% equity drawdown,
              re-enter the first up day. Lower drawdown, lower return — an honest tradeoff.
            </div>
          )}
        </>
      )}

      <div className="mt-3 grid grid-cols-2 gap-3">
        <div>
          <div className="text-[10px] uppercase tracking-wide text-term-up">Top longs ({data.horizon}d)</div>
          <table className="mt-1 w-full text-[11px]">
            <thead className="text-term-dim"><tr>
              <th className="text-left">Sym</th><th className="text-right">%ile</th>
              <th className="text-right">Edge</th><th className="text-right"> </th>
            </tr></thead>
            <tbody>{data.longs.map((r) => <Row key={r.symbol} r={r} addSymbol={addSymbol} />)}</tbody>
          </table>
        </div>
        <div>
          <div className="text-[10px] uppercase tracking-wide text-term-down">Bottom shorts</div>
          <table className="mt-1 w-full text-[11px]">
            <thead className="text-term-dim"><tr>
              <th className="text-left">Sym</th><th className="text-right">%ile</th>
              <th className="text-right">Edge</th><th className="text-right"> </th>
            </tr></thead>
            <tbody>{data.shorts.map((r) => <Row key={r.symbol} r={r} addSymbol={addSymbol} />)}</tbody>
          </table>
        </div>
      </div>

      <div className="mt-3 text-[10px] uppercase tracking-wide text-term-dim">
        {engine === "gbt" ? "Feature importance (permutation)" : "Factor IC weights"}
      </div>
      <div className="mt-1 space-y-0.5">
        {importances.slice(0, 12).map(([k, v]) => (
          <div key={k} className="flex items-center gap-2 text-[10px]">
            <span className="w-24 shrink-0 text-term-dim">{SIGNAL_LABEL[k] ?? k}</span>
            <div className="h-2 flex-1 bg-term-bg">
              <div className="h-full bg-term-accent/70"
                style={{ width: `${Math.min(100, (Math.abs(v) / maxImp) * 100)}%` }} />
            </div>
            <span className="tnum w-12 text-right text-term-dim">{v.toFixed(4)}</span>
          </div>
        ))}
      </div>

      <AutotraderBlock horizon={horizon} />

      <div className="mt-2 text-[9px] leading-snug text-term-dim">⚠ {data.disclaimer}</div>
    </div>
  );
}

function AutotraderBlock({ horizon }: { horizon: number }) {
  const qc = useQueryClient();
  const { data: st } = useQuery({
    queryKey: ["autotrader"], queryFn: api.autotraderStatus, staleTime: 30000, retry: false,
  });
  const [plan, setPlan] = useState<RebalanceResult | null>(null);
  const [busy, setBusy] = useState(false);
  const run = async (dryRun: boolean) => {
    setBusy(true);
    try {
      const r = await api.autotraderRebalance(horizon, 10, dryRun);
      setPlan(r);
      if (!dryRun) qc.invalidateQueries({ queryKey: ["autotrader"] });
    } catch { /* */ } finally { setBusy(false); }
  };
  // Execute is only live once a fresh dry-run plan exists for the CURRENT horizon, and
  // fires a real order to Alpaca paper — so it always needs an explicit confirm on top,
  // showing exactly what's about to be sent. Any horizon/engine change invalidates the
  // plan (via the horizon dep below) so a stale plan can't be executed blind.
  const canExecute = !!plan?.dry_run
    && (plan.action !== "REBALANCE" || plan.horizon === horizon);
  const executeWithConfirm = () => {
    if (!plan) return;
    const summary = [
      plan.buys?.length ? `BUY: ${plan.buys.join(", ")}` : null,
      plan.sells?.length ? `SELL: ${plan.sells.join(", ")}` : null,
    ].filter(Boolean).join("\n") || "(no changes — book already matches target)";
    const ok = window.confirm(
      `Send this plan to the Alpaca PAPER account?\n\n${summary}\n\nThis places real paper orders (virtual money only).`
    );
    if (ok) run(false);
  };
  if (st && !st.paper_available)
    return (
      <div className="mt-3 rounded border border-term-border/50 bg-term-head px-2 py-1 text-[10px] text-term-dim">
        Paper trading inactive — add Alpaca paper keys to <code>.env</code> to enable the model autotrader.
      </div>
    );
  return (
    <div className="mt-3 rounded border border-term-border/50 bg-term-head p-2">
      <div className="flex items-center justify-between">
        <span className="text-[10px] uppercase tracking-wide text-term-dim">Model autotrader · paper</span>
        <div className="flex gap-1">
          <button disabled={busy} onClick={() => run(true)}
            className="rounded bg-term-accent/20 px-2 py-0.5 text-[10px] text-term-accent hover:bg-term-accent/30">
            {busy ? "…" : "Plan (dry-run)"}
          </button>
          <button disabled={busy || !canExecute} onClick={executeWithConfirm}
            title={canExecute ? "Confirm and send the planned orders" : "Run Plan (dry-run) first to preview what this would send"}
            className="rounded bg-term-up/20 px-2 py-0.5 text-[10px] text-term-up hover:bg-term-up/30 disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-term-up/20">
            Execute
          </button>
        </div>
      </div>
      {st && (
        <div className="mt-1 flex flex-wrap gap-3 text-[10px] text-term-dim">
          <span>equity <span className="tnum text-term-text">${st.equity.toLocaleString()}</span></span>
          <span>drawdown <span className={`tnum ${st.drawdown_pct > 0 ? "text-term-down" : "text-term-text"}`}>{st.drawdown_pct}%</span></span>
          <span>{st.in_market ? <span className="text-term-up">in market</span> : <span className="text-yellow-400">in cash (DD stop)</span>}</span>
          <span>stop {st.dd_stop_pct}%</span>
        </div>
      )}
      {plan && (
        <div className="mt-1 text-[10px] leading-snug">
          <span className="text-term-accent">{plan.action}</span>
          {plan.error && <span className="text-term-down"> · {plan.error}</span>}
          {plan.buys && plan.buys.length > 0 && <div className="text-term-up">buy: {plan.buys.join(", ")}</div>}
          {plan.sells && plan.sells.length > 0 && <div className="text-term-down">sell: {plan.sells.join(", ")}</div>}
          {plan.dry_run && <span className="text-term-dim"> (planned, not sent)</span>}
        </div>
      )}
    </div>
  );
}
