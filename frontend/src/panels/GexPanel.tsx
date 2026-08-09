import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { fmtPrice } from "../lib/format";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { PanelMessage } from "../components/Panel";

// $ per 1% move gets large fast — compact it rather than printing 10 digits.
function fmtGex(v: number): string {
  const a = Math.abs(v);
  const s = v < 0 ? "−" : "";
  if (a >= 1e9) return `${s}$${(a / 1e9).toFixed(2)}B`;
  if (a >= 1e6) return `${s}$${(a / 1e6).toFixed(1)}M`;
  if (a >= 1e3) return `${s}$${(a / 1e3).toFixed(0)}K`;
  return `${s}$${a.toFixed(0)}`;
}

export function GexPanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const { data, isLoading } = useQuery({
    queryKey: ["gex", symbol],
    queryFn: () => api.gex(symbol),
    staleTime: 300000,
  });

  if (isLoading) return <PanelMessage>Computing gamma exposure for {symbol}…</PanelMessage>;
  if (!data || data.error) return <PanelMessage>{data?.error ?? "No gamma data"} for {symbol}.</PanelMessage>;

  const spot = data.spot;
  // Only strikes near spot carry meaningful gamma; the tails are noise.
  const near = data.strikes.filter((b) => Math.abs(b.strike / spot - 1) <= 0.08);
  const rows = near.length >= 5 ? near : data.strikes;
  const peak = Math.max(...rows.map((b) => Math.abs(b.net_gex)), 1);
  const positive = data.regime === "positive";
  const flipPct = data.flip_point ? (data.flip_point / spot - 1) * 100 : null;

  return (
    <div className="flex h-full flex-col overflow-auto p-2 text-xs">
      <div className="flex items-center justify-between">
        <div>
          <span className="text-sm font-bold">{symbol}</span>
          <span className="ml-2 text-term-dim">spot {fmtPrice(spot)}</span>
          <span className="ml-2 text-[10px] text-term-dim">
            · {data.expiration} ({data.days_to_exp}d)
          </span>
        </div>
        <FreshnessBadge f="~15m DELAYED" src="yfinance OI + local BS" />
      </div>

      {/* regime is the headline: which vol behaviour dealers are hedging into */}
      <div className={`mt-2 rounded border px-2 py-1.5 ${positive
        ? "border-term-up/40 bg-term-up/10" : "border-term-down/40 bg-term-down/10"}`}>
        <div className="flex items-baseline justify-between">
          <span className={`text-sm font-bold ${positive ? "text-term-up" : "text-term-down"}`}>
            {positive ? "POSITIVE GAMMA" : "NEGATIVE GAMMA"}
          </span>
          <span className="tnum text-sm font-bold">{fmtGex(data.total_gex)}</span>
        </div>
        <div className="mt-0.5 text-[10px] leading-snug text-term-dim">
          {positive
            ? "Dealers hedge against moves — vol suppressed, moves tend to mean-revert."
            : "Dealers hedge with moves — vol amplified, moves tend to extend."}
          {" "}Net $ of dealer gamma per 1% move.
        </div>
      </div>

      <div className="mt-2 grid grid-cols-2 gap-1.5">
        <div className="rounded border border-term-border/50 bg-term-head px-2 py-1">
          <div className="text-[9px] uppercase tracking-wide text-term-dim">Zero-gamma flip</div>
          <div className="tnum text-sm font-bold text-term-accent">
            {data.flip_point ? fmtPrice(data.flip_point) : "—"}
          </div>
          {flipPct !== null && (
            <div className="text-[9px] text-term-dim">
              {flipPct >= 0 ? "+" : ""}{flipPct.toFixed(2)}% vs spot
            </div>
          )}
        </div>
        <div className="rounded border border-term-border/50 bg-term-head px-2 py-1">
          <div className="text-[9px] uppercase tracking-wide text-term-dim">Spot vs flip</div>
          <div className={`text-sm font-bold ${positive ? "text-term-up" : "text-term-down"}`}>
            {data.flip_point == null ? "—" : spot >= data.flip_point ? "above" : "below"}
          </div>
          <div className="text-[9px] text-term-dim">{data.strikes.length} strikes</div>
        </div>
      </div>

      <div className="mt-2 text-[10px] uppercase tracking-wide text-term-dim">
        Net gamma by strike · ±8% around spot
      </div>
      <div className="mt-1 space-y-px">
        {rows.map((b) => {
          const w = (Math.abs(b.net_gex) / peak) * 50; // half-width, centred axis
          const pos = b.net_gex >= 0;
          const atSpot = Math.abs(b.strike - spot) < spot * 0.0015;
          return (
            <div key={b.strike} className="flex items-center gap-1 text-[9px]"
                 title={`${b.strike}: ${fmtGex(b.net_gex)} | call OI ${b.call_oi} / put OI ${b.put_oi}`}>
              <span className={`tnum w-12 shrink-0 text-right ${atSpot
                ? "font-bold text-term-accent" : "text-term-dim"}`}>
                {b.strike}
              </span>
              <div className="relative h-2.5 flex-1">
                {/* centre line = zero; bars grow left for negative, right for positive */}
                <div className="absolute inset-y-0 left-1/2 w-px bg-term-border" />
                <div
                  className={`absolute inset-y-0 ${pos ? "bg-term-up/70" : "bg-term-down/70"}`}
                  style={pos
                    ? { left: "50%", width: `${w}%` }
                    : { right: "50%", width: `${w}%` }}
                />
              </div>
              <span className={`tnum w-14 shrink-0 ${pos ? "text-term-up" : "text-term-down"}`}>
                {fmtGex(b.net_gex)}
              </span>
            </div>
          );
        })}
      </div>

      <div className="mt-2 text-[10px] uppercase tracking-wide text-term-dim">
        Largest absolute strikes
      </div>
      <table className="mt-1 w-full text-[10px]">
        <thead className="text-term-dim"><tr>
          <th className="text-left font-normal">Strike</th>
          <th className="text-right font-normal">Net gamma</th>
          <th className="text-right font-normal">Call OI</th>
          <th className="text-right font-normal">Put OI</th>
        </tr></thead>
        <tbody>
          {data.top_strikes.map((b) => (
            <tr key={b.strike} className="border-b border-term-border/20">
              <td className="tnum py-0.5 font-semibold">{b.strike}</td>
              <td className={`tnum text-right ${b.net_gex >= 0 ? "text-term-up" : "text-term-down"}`}>
                {fmtGex(b.net_gex)}
              </td>
              <td className="tnum text-right text-term-dim">{b.call_oi || "—"}</td>
              <td className="tnum text-right text-term-dim">{b.put_oi || "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="mt-2 text-[9px] leading-snug text-term-dim">⚠ {data.disclaimer}</div>
    </div>
  );
}
