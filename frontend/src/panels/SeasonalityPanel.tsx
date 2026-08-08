import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { PanelMessage } from "../components/Panel";

// red (neg) -> green (pos), saturating around ±maxAbs
function cell(v: number | null, maxAbs: number): string {
  if (v === null || v === undefined) return "transparent";
  const t = Math.max(-1, Math.min(1, v / maxAbs));
  return t >= 0 ? `rgba(22,199,132,${0.1 + t * 0.55})` : `rgba(234,57,67,${0.1 + -t * 0.55})`;
}

export function SeasonalityPanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const { data, isLoading } = useQuery({
    queryKey: ["seasonality", symbol],
    queryFn: () => api.seasonality(symbol),
    staleTime: 3600_000,
  });

  if (isLoading) return <PanelMessage>Loading seasonality…</PanelMessage>;
  if (!data || data.error) return <PanelMessage>{data?.error ?? "No data"} for {symbol}.</PanelMessage>;

  const all = data.grid.flatMap((r) => r.returns).filter((v): v is number => v != null).map(Math.abs);
  const maxAbs = Math.max(5, ...all);

  return (
    <div className="flex h-full flex-col text-[10px]">
      <div className="border-b border-term-border px-2 py-1 text-[11px]">
        <span className="font-bold">{symbol}</span>
        <span className="ml-2 text-term-dim">monthly returns · {data.years[0]}–{data.years[data.years.length - 1]}</span>
      </div>
      <div className="min-h-0 flex-1 overflow-auto">
        <table className="border-collapse">
          <thead className="sticky top-0 z-10 bg-term-panel">
            <tr>
              <th className="sticky left-0 bg-term-panel px-1 text-term-dim">Yr</th>
              {data.months.map((m) => <th key={m} className="px-1 py-0.5 text-term-dim">{m}</th>)}
            </tr>
          </thead>
          <tbody>
            {data.grid.slice().reverse().map((r) => (
              <tr key={r.year}>
                <td className="sticky left-0 bg-term-panel px-1 font-semibold text-term-dim">{r.year}</td>
                {r.returns.map((v, i) => (
                  <td key={i} className="tnum px-1 py-0.5 text-center" style={{ background: cell(v, maxAbs) }}
                      title={v != null ? `${v}%` : ""}>
                    {v != null ? v.toFixed(1) : ""}
                  </td>
                ))}
              </tr>
            ))}
            {/* average row */}
            <tr className="border-t-2 border-term-border">
              <td className="sticky left-0 bg-term-head px-1 font-bold text-term-accent">Avg</td>
              {data.monthly_stats.map((s, i) => (
                <td key={i} className="tnum px-1 py-0.5 text-center font-bold" style={{ background: cell(s.avg_return, maxAbs) }}>
                  {s.avg_return != null ? s.avg_return.toFixed(1) : ""}
                </td>
              ))}
            </tr>
            {/* positive-frequency row */}
            <tr>
              <td className="sticky left-0 bg-term-head px-1 text-term-dim">Pos%</td>
              {data.monthly_stats.map((s, i) => (
                <td key={i} className={`tnum px-1 py-0.5 text-center ${(s.positive_pct ?? 0) >= 60 ? "text-term-up" : (s.positive_pct ?? 100) <= 40 ? "text-term-down" : "text-term-dim"}`}>
                  {s.positive_pct != null ? s.positive_pct.toFixed(0) : ""}
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  );
}
