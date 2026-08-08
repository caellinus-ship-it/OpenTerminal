import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { fmtPrice, fmtPct, fmtCompact, deltaClass } from "../lib/format";
import { PanelMessage } from "../components/Panel";

export function PortfolioPanel() {
  const acct = useQuery({ queryKey: ["account"], queryFn: api.account, refetchInterval: 8000, retry: 5 });
  const pos = useQuery({ queryKey: ["positions"], queryFn: api.positions, refetchInterval: 8000, retry: 3 });

  if (acct.isError) { const km = String((acct.error as Error)?.message ?? "").includes("424");
    return <PanelMessage>{km ? "Alpaca keys not configured — add keys to .env." : "Connecting to broker… (retrying)"}</PanelMessage>; }

  const a = acct.data;
  const dayPL = a ? a.equity - a.last_equity : 0;
  const dayPct = a && a.last_equity ? (dayPL / a.last_equity) * 100 : 0;
  const posList = pos.data ?? [];
  const posMV = posList.reduce((s, p) => s + (p.market_value ?? 0), 0);
  const posPL = posList.reduce((s, p) => s + (p.unrealized_pl ?? 0), 0);

  return (
    <div className="flex h-full flex-col p-2 text-xs">
      <div className="mb-2 flex flex-wrap items-end gap-4">
        <div><div className="text-term-dim">Equity</div><div className="tnum text-base font-bold">${fmtPrice(a?.equity)}</div></div>
        <div><div className="text-term-dim">Cash</div><div className="tnum">${fmtPrice(a?.cash)}</div></div>
        <div><div className="text-term-dim">Invested</div><div className="tnum">${fmtPrice(posMV)}</div></div>
        <div><div className="text-term-dim">Open P&L</div><div className={`tnum ${deltaClass(posPL)}`}>${fmtPrice(posPL)}</div></div>
        <div><div className="text-term-dim">Day P&L</div><div className={`tnum ${deltaClass(dayPL)}`}>${fmtPrice(dayPL)} ({fmtPct(dayPct)})</div></div>
        <div className="rounded bg-term-up/10 px-2 py-0.5 text-[10px] text-term-up">PAPER · {a?.status}</div>
      </div>
      <div className="min-h-0 flex-1 overflow-auto">
        <table className="w-full">
          <thead className="sticky top-0 bg-term-panel text-term-dim">
            <tr className="text-left">
              <th className="py-1">Symbol</th><th className="text-right">Qty</th>
              <th className="text-right">Avg</th><th className="text-right">Price</th>
              <th className="text-right">Mkt Val</th><th className="text-right">Unrl P&L</th><th className="text-right">%</th>
            </tr>
          </thead>
          <tbody>
            {pos.data?.length === 0 && (
              <tr><td colSpan={7} className="py-3 text-center text-term-dim">No open positions in the paper account.</td></tr>
            )}
            {pos.data?.map((p) => (
              <tr key={p.symbol} className="border-b border-term-border/40">
                <td className="py-1 font-semibold">{p.symbol}</td>
                <td className="tnum text-right">{fmtPrice(p.qty)}</td>
                <td className="tnum text-right">{fmtPrice(p.avg_entry)}</td>
                <td className="tnum text-right">{fmtPrice(p.current_price)}</td>
                <td className="tnum text-right">{fmtCompact(p.market_value)}</td>
                <td className={`tnum text-right ${deltaClass(p.unrealized_pl)}`}>{fmtPrice(p.unrealized_pl)}</td>
                <td className={`tnum text-right ${deltaClass(p.unrealized_pl_pct)}`}>{fmtPct(p.unrealized_pl_pct)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
