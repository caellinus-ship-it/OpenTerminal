import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { fmtNum, deltaClass } from "../lib/format";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { PanelMessage } from "../components/Panel";

function Spark({ values }: { values: number[] }) {
  if (values.length < 2) return null;
  const w = 80, h = 22;
  const min = Math.min(...values), max = Math.max(...values);
  const span = max - min || 1;
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * w},${h - ((v - min) / span) * h}`).join(" ");
  const up = values[values.length - 1] >= values[0];
  return (
    <svg width={w} height={h} className="overflow-visible">
      <polyline points={pts} fill="none" stroke={up ? "#16c784" : "#ea3943"} strokeWidth="1.2" />
    </svg>
  );
}

export function MacroPanel() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["macroDashboard"],
    queryFn: api.macroDashboard,
    retry: false,
    refetchInterval: 3600_000,
  });

  if (error) return <PanelMessage>Add a free <code className="mx-1 text-term-accent">FRED_API_KEY</code> to .env to enable the macro dashboard (fred.stlouisfed.org).</PanelMessage>;
  if (isLoading) return <PanelMessage>Loading macro…</PanelMessage>;

  return (
    <div className="flex h-full flex-col">
      <div className="flex justify-end border-b border-term-border px-2 py-1"><FreshnessBadge f="EOD" src="FRED" /></div>
      <div className="min-h-0 flex-1 overflow-auto">
        {data?.map((s) => {
          const pts = s.points.map((p) => p.value);
          const last = pts[pts.length - 1];
          const prev = pts[pts.length - 2] ?? last;
          const chg = last - prev;
          return (
            <div key={s.series_id} className="flex items-center justify-between border-b border-term-border/40 px-2 py-1.5">
              <div>
                <div className="text-xs font-semibold">{s.title}</div>
                <div className="text-[10px] text-term-dim">{s.series_id} · {s.points[s.points.length - 1]?.time}</div>
              </div>
              <div className="flex items-center gap-3">
                <Spark values={pts.slice(-48)} />
                <div className="text-right">
                  <div className="tnum text-sm font-bold">{fmtNum(last, 2)}</div>
                  <div className={`tnum text-[10px] ${deltaClass(chg)}`}>{chg > 0 ? "+" : ""}{fmtNum(chg, 2)}</div>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
