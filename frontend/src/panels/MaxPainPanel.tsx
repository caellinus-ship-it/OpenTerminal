import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { fmtPrice, fmtCompact } from "../lib/format";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { PanelMessage } from "../components/Panel";

export function MaxPainPanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const [exp, setExp] = useState<string | undefined>(undefined);
  const { data, isLoading } = useQuery({
    queryKey: ["maxpain", symbol, exp],
    queryFn: () => api.maxPain(symbol, exp),
  });

  if (isLoading) return <PanelMessage>Loading open interest…</PanelMessage>;
  if (!data || data.max_pain === null) return <PanelMessage>No options OI for {symbol}.</PanelMessage>;

  // focus strikes around spot/max-pain for a readable OI ladder
  const maxOI = Math.max(1, ...data.by_strike.map((s) => Math.max(s.call_oi, s.put_oi)));
  const center = data.spot ?? data.max_pain ?? 0;
  const near = data.by_strike
    .filter((s) => Math.abs(s.strike - center) <= center * 0.12)
    .sort((a, b) => b.strike - a.strike);

  return (
    <div className="flex h-full flex-col text-xs">
      <div className="flex items-center justify-between border-b border-term-border px-2 py-1">
        <div className="flex items-center gap-2">
          <span className="font-bold">{symbol}</span>
          <select value={data.expiration ?? ""} onChange={(e) => setExp(e.target.value)}
            className="bg-term-head px-1 py-0.5 text-[10px] outline-none">
            {data.expirations.map((e) => <option key={e} value={e}>{e}</option>)}
          </select>
        </div>
        <FreshnessBadge f={data.freshness} src="yfinance" />
      </div>

      <div className="grid grid-cols-3 gap-1 border-b border-term-border p-2 text-center">
        <div><div className="text-[10px] text-term-dim">Max Pain</div><div className="tnum text-sm font-bold text-term-accent">{fmtPrice(data.max_pain)}</div></div>
        <div><div className="text-[10px] text-term-dim">Spot</div><div className="tnum text-sm font-bold">{fmtPrice(data.spot)}</div></div>
        <div><div className="text-[10px] text-term-dim">Put/Call OI</div><div className={`tnum text-sm font-bold ${(data.put_call_ratio ?? 1) > 1 ? "text-term-down" : "text-term-up"}`}>{data.put_call_ratio ?? "—"}</div></div>
      </div>

      <div className="flex items-center justify-between px-2 py-0.5 text-[9px] text-term-dim">
        <span>← CALL OI</span><span>strike</span><span>PUT OI →</span>
      </div>
      <div className="min-h-0 flex-1 overflow-auto px-1">
        {near.map((s) => {
          const atMaxPain = s.strike === data.max_pain;
          const nearSpot = data.spot != null && Math.abs(s.strike - data.spot) < (data.spot * 0.005);
          return (
            <div key={s.strike} className={`flex items-center gap-1 py-px ${atMaxPain ? "bg-term-accent/10" : ""}`}>
              <div className="flex flex-1 justify-end">
                <div className="h-3 bg-term-up/50" style={{ width: `${(s.call_oi / maxOI) * 100}%` }} />
              </div>
              <div className={`tnum w-14 text-center text-[10px] ${nearSpot ? "font-bold text-term-text" : atMaxPain ? "text-term-accent" : "text-term-dim"}`}>
                {fmtPrice(s.strike)}
              </div>
              <div className="flex flex-1 justify-start">
                <div className="h-3 bg-term-down/50" style={{ width: `${(s.put_oi / maxOI) * 100}%` }} />
              </div>
            </div>
          );
        })}
      </div>
      <div className="border-t border-term-border px-2 py-0.5 text-[9px] text-term-dim">
        Total OI · calls {fmtCompact(data.total_call_oi)} · puts {fmtCompact(data.total_put_oi)}
      </div>
    </div>
  );
}
