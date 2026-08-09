import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useStore } from "../store/useStore";
import { fmtCompact, fmtPct, deltaClass } from "../lib/format";
import { PanelMessage } from "../components/Panel";

// Percentile drives the colour everywhere in this panel, so keep one mapping.
const pctClass = (p: number) =>
  p >= 80 ? "text-term-up" : p <= 20 ? "text-term-down" : "text-term-dim";

export function BookDiffPanel() {
  const setChannelSymbol = useStore((s) => s.setChannelSymbol);
  const { data, isLoading } = useQuery({
    queryKey: ["modelDiff"],
    queryFn: () => api.modelDiff(),
    staleTime: 300000,
  });

  if (isLoading) return <PanelMessage>Comparing your book against the model…</PanelMessage>;
  if (!data || data.error) return <PanelMessage>{data?.error ?? "No comparison available."}</PanelMessage>;

  const jump = (s: string) => setChannelSymbol("1", s);

  return (
    <div className="flex h-full flex-col overflow-auto p-2 text-xs">
      <div>
        <span className="text-sm font-bold">Book vs Model</span>
        <span className="ml-2 text-[10px] text-term-dim">
          {data.n_positions} positions · as of {data.as_of} · {data.horizon}d
        </span>
      </div>

      <div className="mt-2 grid grid-cols-3 gap-1.5">
        <div className="rounded border border-term-border/50 bg-term-head px-2 py-1">
          <div className="text-[9px] uppercase tracking-wide text-term-dim">Capital model likes</div>
          <div className="tnum text-sm font-bold text-term-up">{data.pct_capital_model_likes}%</div>
        </div>
        <div className="rounded border border-term-border/50 bg-term-head px-2 py-1">
          <div className="text-[9px] uppercase tracking-wide text-term-dim">Model dislikes</div>
          <div className={`tnum text-sm font-bold ${data.pct_capital_model_dislikes > 0
            ? "text-term-down" : "text-term-dim"}`}>
            {data.pct_capital_model_dislikes}%
          </div>
        </div>
        <div className="rounded border border-term-border/50 bg-term-head px-2 py-1">
          <div className="text-[9px] uppercase tracking-wide text-term-dim">Rated / unrated</div>
          <div className="tnum text-sm font-bold">
            {data.n_rated}<span className="text-term-dim"> / {data.n_unrated}</span>
          </div>
        </div>
      </div>

      {data.disliked.length > 0 && (
        <>
          <div className="mt-3 text-[10px] uppercase tracking-wide text-term-down">
            ▼ Held, but in the model's bottom quintile
          </div>
          <table className="mt-1 w-full text-[11px]">
            <thead className="text-term-dim"><tr>
              <th className="text-left font-normal">Sym</th>
              <th className="text-right font-normal">%ile</th>
              <th className="text-right font-normal">Mkt val</th>
              <th className="text-right font-normal">P&amp;L</th>
            </tr></thead>
            <tbody>
              {data.disliked.map((r) => (
                <tr key={r.symbol} onClick={() => jump(r.symbol)}
                    className="cursor-pointer border-b border-term-border/20 hover:bg-term-head">
                  <td className="py-0.5 font-semibold">{r.symbol}</td>
                  <td className="tnum text-right text-term-down">{r.percentile}</td>
                  <td className="tnum text-right">{fmtCompact(r.market_value)}</td>
                  <td className={`tnum text-right ${deltaClass(r.unrealized_pl_pct)}`}>
                    {fmtPct(r.unrealized_pl_pct)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}

      <div className="mt-3 text-[10px] uppercase tracking-wide text-term-dim">
        Your positions · weakest model view first
      </div>
      <table className="mt-1 w-full text-[11px]">
        <thead className="text-term-dim"><tr>
          <th className="text-left font-normal">Sym</th>
          <th className="text-right font-normal">%ile</th>
          <th className="text-right font-normal">Edge</th>
          <th className="text-right font-normal">Mkt val</th>
          <th className="text-right font-normal">P&amp;L</th>
        </tr></thead>
        <tbody>
          {data.held.map((r) => (
            <tr key={r.symbol} onClick={() => jump(r.symbol)}
                className="cursor-pointer border-b border-term-border/20 hover:bg-term-head"
                title={r.verdict}>
              <td className="py-0.5 font-semibold">{r.symbol}</td>
              <td className={`tnum text-right ${pctClass(r.percentile)}`}>{r.percentile}</td>
              <td className={`tnum text-right ${r.expected_edge_pct >= 0 ? "text-term-up" : "text-term-down"}`}>
                {r.expected_edge_pct > 0 ? "+" : ""}{r.expected_edge_pct}%
              </td>
              <td className="tnum text-right text-term-dim">{fmtCompact(r.market_value)}</td>
              <td className={`tnum text-right ${deltaClass(r.unrealized_pl_pct)}`}>
                {fmtPct(r.unrealized_pl_pct)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {data.missing_longs.length > 0 && (
        <>
          <div className="mt-3 text-[10px] uppercase tracking-wide text-term-up">
            ▲ Model longs you don't hold
          </div>
          <div className="mt-1 flex flex-wrap gap-1">
            {data.missing_longs.map((r) => (
              <button key={r.symbol} onClick={() => jump(r.symbol)}
                className="rounded border border-term-up/40 bg-term-up/10 px-1.5 py-0.5 text-[10px] text-term-up hover:bg-term-up/20"
                title={`percentile ${r.percentile} · expected edge ${r.expected_edge_pct}%`}>
                {r.symbol} <span className="text-term-dim">{r.percentile}</span>
              </button>
            ))}
          </div>
        </>
      )}

      {data.unrated.length > 0 && (
        <>
          <div className="mt-3 text-[10px] uppercase tracking-wide text-term-dim">
            Not in the model's universe — no opinion
          </div>
          <div className="mt-1 flex flex-wrap gap-1">
            {data.unrated.map((r) => (
              <span key={r.symbol}
                className="rounded bg-term-head px-1.5 py-0.5 text-[10px] text-term-dim">
                {r.symbol}
              </span>
            ))}
          </div>
        </>
      )}

      <div className="mt-2 text-[9px] leading-snug text-term-dim">⚠ {data.disclaimer}</div>
    </div>
  );
}
