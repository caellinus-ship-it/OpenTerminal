import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useStore } from "../store/useStore";
import { PanelMessage } from "../components/Panel";

const LOOKBACKS = [30, 90, 180];

// -1 (red, hedge) -> 0 (neutral) -> +1 (green, redundant)
function corrColor(v: number | null): string {
  if (v === null) return "transparent";
  if (v >= 0) return `rgba(234, 57, 67, ${0.1 + v * 0.55})`;   // positive corr = red (less diversified)
  return `rgba(22, 199, 132, ${0.1 + -v * 0.55})`;             // negative corr = green (hedge)
}

export function CorrelationPanel() {
  const watchlist = useStore((s) => s.watchlist);
  const [lookback, setLookback] = useState(90);
  const { data, isLoading } = useQuery({
    queryKey: ["correlation", watchlist, lookback],
    queryFn: () => api.correlation(watchlist, lookback),
    enabled: watchlist.length >= 2,
  });

  if (watchlist.length < 2) return <PanelMessage>Add at least 2 watchlist symbols to see correlations.</PanelMessage>;
  if (isLoading) return <PanelMessage>Computing correlations…</PanelMessage>;
  if (!data) return <PanelMessage>No correlation data.</PanelMessage>;

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-term-border px-2 py-1">
        <span className="text-[11px] text-term-dim">
          Avg pairwise <span className={`tnum font-bold ${(data.avg_correlation ?? 0) > 0.5 ? "text-term-down" : "text-term-up"}`}>{data.avg_correlation ?? "—"}</span>
          <span className="ml-1">{(data.avg_correlation ?? 0) > 0.5 ? "· concentrated" : "· diversified"}</span>
        </span>
        <div className="flex gap-1">
          {LOOKBACKS.map((lb) => (
            <button key={lb} onClick={() => setLookback(lb)}
              className={`rounded px-1.5 py-0.5 text-[10px] ${lookback === lb ? "bg-term-accent text-black" : "text-term-dim hover:text-term-text"}`}>{lb}d</button>
          ))}
        </div>
      </div>
      <div className="min-h-0 flex-1 overflow-auto p-1">
        <table className="border-collapse text-[10px]">
          <thead>
            <tr>
              <th className="sticky left-0 bg-term-panel" />
              {data.symbols.map((s) => <th key={s} className="px-1 py-0.5 text-term-dim">{s}</th>)}
            </tr>
          </thead>
          <tbody>
            {data.matrix.map((row, i) => (
              <tr key={data.symbols[i]}>
                <td className="sticky left-0 bg-term-panel px-1 font-semibold text-term-dim">{data.symbols[i]}</td>
                {row.map((v, j) => (
                  <td key={j} className="tnum px-1.5 py-1 text-center" style={{ background: corrColor(v) }}
                      title={`${data.symbols[i]} · ${data.symbols[j]}: ${v}`}>
                    {v === null ? "—" : v.toFixed(2)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="border-t border-term-border px-2 py-0.5 text-[9px] text-term-dim">
        <span className="text-term-down">red</span> = move together · <span className="text-term-up">green</span> = hedge
      </div>
    </div>
  );
}
