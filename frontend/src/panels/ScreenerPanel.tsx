import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { API_BASE } from "../lib/api";
import { useStore } from "../store/useStore";
import { fmtCompact, fmtNum, fmtPrice, fmtPct, deltaClass } from "../lib/format";
import { PanelMessage } from "../components/Panel";

// yfinance sector names (static so the dropdown is populated instantly, not
// dependent on the slow universe snapshot).
const SECTORS = [
  "Basic Materials", "Communication Services", "Consumer Cyclical",
  "Consumer Defensive", "Energy", "Financial Services", "Healthcare",
  "Industrials", "Real Estate", "Technology", "Utilities",
];

interface Row {
  symbol: string; name: string | null; sector: string | null;
  price: number | null; change_pct: number | null; market_cap: number | null;
  pe_ratio: number | null; dividend_yield: number | null; beta: number | null;
}
interface ScreenResult { count: number; results: Row[]; sectors: string[]; universe_size: number; }

async function runScreen(body: unknown): Promise<ScreenResult> {
  const r = await fetch(`${API_BASE}/api/screener`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`${r.status}`);
  return r.json();
}

export function ScreenerPanel() {
  const setActiveSymbol = useStore((s) => s.setActiveSymbol);
  const [sector, setSector] = useState("");
  const [peMax, setPeMax] = useState("");
  const [divMin, setDivMin] = useState("");
  const [sortBy, setSortBy] = useState("market_cap");
  const [filters, setFilters] = useState<Record<string, unknown>>({ sort_by: "market_cap", desc: true });

  const { data, isFetching } = useQuery({
    queryKey: ["screen", filters],
    queryFn: () => runScreen(filters),
  });

  const apply = () => setFilters({
    sector: sector || null,
    pe_max: peMax ? Number(peMax) : null,
    div_min: divMin ? Number(divMin) : null,
    sort_by: sortBy, desc: true,
  });

  return (
    <div className="flex h-full flex-col text-xs">
      <div className="flex flex-wrap items-end gap-1 border-b border-term-border p-2">
        <select value={sector} onChange={(e) => setSector(e.target.value)} className="bg-term-head px-1 py-1 outline-none">
          <option value="">All sectors</option>
          {SECTORS.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        <input value={peMax} onChange={(e) => setPeMax(e.target.value)} placeholder="P/E ≤" className="w-16 bg-term-head px-2 py-1 outline-none" />
        <input value={divMin} onChange={(e) => setDivMin(e.target.value)} placeholder="Div% ≥" className="w-16 bg-term-head px-2 py-1 outline-none" />
        <select value={sortBy} onChange={(e) => setSortBy(e.target.value)} className="bg-term-head px-1 py-1 outline-none">
          <option value="market_cap">Mkt Cap</option><option value="change_pct">% Chg</option>
          <option value="pe_ratio">P/E</option><option value="dividend_yield">Div Yield</option>
        </select>
        <button onClick={apply} className="rounded bg-term-accent/20 px-2 py-1 text-term-accent hover:bg-term-accent/30">Screen</button>
        <span className="ml-auto text-term-dim">{data ? `${data.count}/${data.universe_size}` : ""}</span>
      </div>
      <div className="min-h-0 flex-1 overflow-auto">
        {isFetching && !data ? <PanelMessage>Screening universe…</PanelMessage> : (
          <table className="w-full">
            <thead className="sticky top-0 bg-term-panel text-term-dim">
              <tr className="text-left"><th className="py-1 pl-2">Sym</th><th className="text-right">Price</th><th className="text-right">%</th><th className="text-right">Cap</th><th className="text-right">P/E</th><th className="pr-2 text-right">Div%</th></tr>
            </thead>
            <tbody>
              {data?.results.map((r) => (
                <tr key={r.symbol} onClick={() => setActiveSymbol(r.symbol)} className="cursor-pointer border-b border-term-border/30 hover:bg-term-head">
                  <td className="py-1 pl-2 font-semibold">{r.symbol}</td>
                  <td className="tnum text-right">{fmtPrice(r.price)}</td>
                  <td className={`tnum text-right ${deltaClass(r.change_pct)}`}>{fmtPct(r.change_pct)}</td>
                  <td className="tnum text-right">{fmtCompact(r.market_cap)}</td>
                  <td className="tnum text-right">{fmtNum(r.pe_ratio, 1)}</td>
                  <td className="tnum pr-2 text-right">{r.dividend_yield ? fmtNum(r.dividend_yield, 2) : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
