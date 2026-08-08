import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { fmtNum, fmtCompact } from "../lib/format";
import { PanelMessage } from "../components/Panel";

const pct = (v: number | null | undefined) => v == null ? "—" : `${(v * 100).toFixed(1)}%`;
const x = (v: number | null | undefined) => v == null ? "—" : `${fmtNum(v, 2)}×`;
const num = (v: number | null | undefined, d = 2) => v == null ? "—" : fmtNum(v, d);

function Section({ title, rows }: { title: string; rows: [string, string][] }) {
  return (
    <div>
      <div className="mb-0.5 mt-2 text-[10px] font-bold uppercase tracking-wide text-term-accent">{title}</div>
      <div className="grid grid-cols-2 gap-x-3">
        {rows.map(([k, v]) => (
          <div key={k} className="flex justify-between border-b border-term-border/30 py-0.5">
            <span className="text-term-dim">{k}</span><span className="tnum">{v}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function KeyStatsPanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const { data, isLoading } = useQuery({ queryKey: ["keystats", symbol], queryFn: () => api.keyStats(symbol), staleTime: 3600_000 });
  if (isLoading) return <PanelMessage>Loading statistics…</PanelMessage>;
  if (!data) return <PanelMessage>No data for {symbol}.</PanelMessage>;
  const v = data.valuation, p = data.profitability, b = data.balance, s = data.share_stats, d = data.dividend;

  return (
    <div className="h-full overflow-auto p-2 text-[11px]">
      <div className="flex items-baseline justify-between">
        <span className="text-sm font-bold">{symbol}</span>
        <span className="text-[10px] text-term-dim">{data.sector} · {data.employees ? fmtCompact(data.employees) + " emp" : ""}</span>
      </div>
      <Section title="Valuation" rows={[
        ["Market Cap", fmtCompact(v.market_cap)], ["Enterprise Val", fmtCompact(v.enterprise_value)],
        ["Trailing P/E", num(v.trailing_pe)], ["Forward P/E", num(v.forward_pe)],
        ["PEG", num(v.peg)], ["Price/Book", num(v.price_to_book)],
        ["Price/Sales", num(v.price_to_sales)], ["EV/EBITDA", num(v.ev_to_ebitda)],
        ["EV/Revenue", num(v.ev_to_revenue)], ["Book Value", "$" + num(v.book_value)],
      ]} />
      <Section title="Profitability & Growth" rows={[
        ["Gross Margin", pct(p.gross_margin)], ["Operating Margin", pct(p.operating_margin)],
        ["Profit Margin", pct(p.profit_margin)], ["ROE", pct(p.roe)],
        ["ROA", pct(p.roa)], ["Revenue", fmtCompact(p.revenue)],
        ["Rev/Share", "$" + num(p.revenue_per_share)], ["EBITDA", fmtCompact(p.ebitda)],
        ["Revenue Growth", pct(p.revenue_growth)], ["Earnings Growth", pct(p.earnings_growth)],
      ]} />
      <Section title="Balance Sheet" rows={[
        ["Total Cash", fmtCompact(b.total_cash)], ["Total Debt", fmtCompact(b.total_debt)],
        ["Debt/Equity", num(b.debt_to_equity)], ["Current Ratio", num(b.current_ratio)],
        ["Quick Ratio", num(b.quick_ratio)], ["Free Cash Flow", fmtCompact(b.free_cashflow)],
        ["Operating CF", fmtCompact(b.operating_cashflow)],
      ]} />
      <Section title="Shares & Ownership" rows={[
        ["Shares Out", fmtCompact(s.shares_outstanding)], ["Float", fmtCompact(s.float_shares)],
        ["Short % Float", pct(s.short_pct_float)], ["Short Ratio", num(s.short_ratio)],
        ["Shares Short", fmtCompact(s.shares_short)], ["Beta", num(s.beta)],
        ["Insiders %", pct(s.held_pct_insiders)], ["Institutions %", pct(s.held_pct_institutions)],
      ]} />
      <Section title="Dividend" rows={[
        ["Div Rate", d.rate != null ? "$" + num(d.rate) : "—"], ["Div Yield", pct(d.yield)],
        ["Payout Ratio", pct(d.payout_ratio)],
      ]} />
    </div>
  );
}
