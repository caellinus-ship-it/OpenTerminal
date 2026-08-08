import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { fmtPrice } from "../lib/format";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { PanelMessage } from "../components/Panel";

// IV is a magnitude, not a direction — a green/red ramp would wrongly imply
// bullish/bearish. Single amber hue scaled by intensity, matching the
// alpha-ramp convention the sector/correlation/seasonality heatmaps use.
function ivColor(v: number | null, lo: number, hi: number): string {
  if (v === null) return "transparent";
  const t = hi > lo ? (v - lo) / (hi - lo) : 0.5;
  return `rgba(245, 166, 35, ${0.08 + t * 0.62})`;
}

export function IVSurfacePanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const { data, isLoading } = useQuery({
    queryKey: ["ivSurface", symbol],
    queryFn: () => api.ivSurface(symbol),
    staleTime: 300000,
  });

  if (isLoading) return <PanelMessage>Building IV surface for {symbol}…</PanelMessage>;
  if (!data || data.error) return <PanelMessage>{data?.error ?? "No option surface"} for {symbol}.</PanelMessage>;

  const { grid } = data;
  if (!grid?.rows?.length) return <PanelMessage>No liquid strikes for {symbol}.</PanelMessage>;
  const lo = grid.iv_min ?? 0, hi = grid.iv_max ?? 100;
  const atms = grid.rows.map((r) => r.atm_iv);
  const termUp = atms.length > 1 && atms[atms.length - 1] > atms[0];

  return (
    <div className="flex h-full flex-col overflow-auto p-2 text-xs">
      <div className="flex items-center justify-between">
        <div>
          <span className="text-sm font-bold">{symbol}</span>
          <span className="ml-2 text-term-dim">spot {fmtPrice(data.spot)}</span>
          <span className="ml-2 text-[10px] text-term-dim">
            · term {termUp ? "▲ upward" : "▼ inverted"}
          </span>
        </div>
        <FreshnessBadge f="~15m DELAYED" src="yfinance + local BS" />
      </div>

      <div className="mt-2 text-[10px] uppercase tracking-wide text-term-dim">
        Implied vol % · strike / spot
      </div>

      <div className="mt-1 overflow-x-auto">
        <table className="w-full min-w-[440px] text-[10px]">
          <thead className="text-term-dim">
            <tr>
              <th className="sticky left-0 bg-term-panel text-left font-normal">Expiry</th>
              <th className="text-right font-normal">DTE</th>
              {grid.moneyness.map((m) => (
                <th key={m} className={`text-center font-normal ${m === 1 ? "text-term-accent" : ""}`}>
                  {m.toFixed(2)}
                </th>
              ))}
              <th className="text-right font-normal" title="IV at 0.90 moneyness minus IV at 1.10, in vol points. Positive = downside puts richer (usual equity shape); negative = upside calls richer.">
                Skew
              </th>
            </tr>
          </thead>
          <tbody>
            {grid.rows.map((r) => (
              <tr key={r.expiration} className="border-b border-term-border/20">
                <td className="sticky left-0 bg-term-panel py-0.5 pr-2 font-semibold">
                  {r.expiration.slice(2)}
                </td>
                <td className="tnum pr-2 text-right text-term-dim">{r.days_to_exp}</td>
                {r.ivs.map((v, i) => (
                  <td key={i} className="tnum px-1 py-0.5 text-center"
                      style={{ backgroundColor: ivColor(v, lo, hi) }}
                      title={v === null ? "no liquid strike in this band" : `${v}% IV`}>
                    {v === null ? <span className="text-term-dim/40">·</span> : v.toFixed(0)}
                  </td>
                ))}
                <td className={`tnum pl-2 text-right ${
                  r.skew_pts === null ? "text-term-dim"
                    : r.skew_pts > 0 ? "text-term-down" : "text-term-up"}`}>
                  {r.skew_pts === null ? "—" : `${r.skew_pts > 0 ? "+" : ""}${r.skew_pts}`}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="mt-2 text-[10px] uppercase tracking-wide text-term-dim">ATM term structure</div>
      <div className="mt-1 flex items-end gap-0.5">
        {grid.rows.map((r) => {
          const t = hi > lo ? (r.atm_iv - lo) / (hi - lo) : 0.5;
          return (
            <div key={r.expiration} className="flex flex-1 flex-col items-center"
                 title={`${r.expiration} · ${r.days_to_exp}d · ATM ${r.atm_iv}%`}>
              <span className="tnum text-[9px] text-term-dim">{r.atm_iv.toFixed(0)}</span>
              <div className="w-full bg-term-accent/70"
                   style={{ height: `${Math.max(3, 6 + t * 34)}px` }} />
              <span className="text-[8px] text-term-dim">{r.days_to_exp}d</span>
            </div>
          );
        })}
      </div>

      <div className="mt-2 text-[9px] leading-snug text-term-dim">
        ⚠ {data.disclaimer}
      </div>
    </div>
  );
}
