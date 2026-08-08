import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, type SectorRow } from "../lib/api";
import { useStore } from "../store/useStore";
import { fmtPct } from "../lib/format";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { PanelMessage } from "../components/Panel";

type Horizon = "change_1d" | "change_1w" | "change_1m" | "change_3m";
const HORIZONS: { key: Horizon; label: string }[] = [
  { key: "change_1d", label: "1D" }, { key: "change_1w", label: "1W" },
  { key: "change_1m", label: "1M" }, { key: "change_3m", label: "3M" },
];

// map a % change to a red->green background; scale saturates around ±maxAbs
function heatColor(v: number | null, maxAbs: number): string {
  if (v === null) return "transparent";
  const t = Math.max(-1, Math.min(1, v / maxAbs));
  if (t >= 0) return `rgba(22, 199, 132, ${0.12 + t * 0.5})`;
  return `rgba(234, 57, 67, ${0.12 + -t * 0.5})`;
}

export function SectorPanel() {
  const setActiveSymbol = useStore((s) => s.setActiveSymbol);
  const [hz, setHz] = useState<Horizon>("change_1d");
  const { data, isLoading } = useQuery({
    queryKey: ["sectorHeatmap"], queryFn: api.sectorHeatmap, refetchInterval: 30000,
  });

  if (isLoading) return <PanelMessage>Loading sector heatmap…</PanelMessage>;
  if (!data) return <PanelMessage>No sector data.</PanelMessage>;

  const vals = data.sectors.map((s) => s[hz]).filter((v): v is number => v !== null).map(Math.abs);
  const maxAbs = Math.max(2, ...vals);

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-term-border px-2 py-1">
        <div className="flex items-center gap-2">
          <span className="text-[11px] text-term-dim">
            S&P 500 {data.benchmark?.[hz] != null && (
              <span className={(data.benchmark[hz] ?? 0) >= 0 ? "text-term-up" : "text-term-down"}>{fmtPct(data.benchmark[hz])}</span>
            )}
          </span>
          <div className="flex gap-1">
            {HORIZONS.map((h) => (
              <button key={h.key} onClick={() => setHz(h.key)}
                className={`rounded px-1.5 py-0.5 text-[10px] ${hz === h.key ? "bg-term-accent text-black" : "text-term-dim hover:text-term-text"}`}>
                {h.label}
              </button>
            ))}
          </div>
        </div>
        <FreshnessBadge f={data.freshness} src={data.source} />
      </div>
      <div className="grid min-h-0 flex-1 grid-cols-3 gap-1 overflow-auto p-1">
        {data.sectors.map((s: SectorRow) => (
          <button key={s.symbol} onClick={() => setActiveSymbol(s.symbol)}
            className="flex flex-col items-center justify-center rounded border border-term-border/40 p-1 transition hover:border-term-accent/60"
            style={{ background: heatColor(s[hz], maxAbs) }}>
            <span className="text-[10px] font-semibold text-term-text">{s.sector}</span>
            <span className={`tnum text-sm font-bold ${(s[hz] ?? 0) >= 0 ? "text-term-up" : "text-term-down"}`}>{fmtPct(s[hz])}</span>
            <span className="text-[9px] text-term-dim">{s.symbol}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
