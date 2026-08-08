import { useQuery } from "@tanstack/react-query";
import { API_BASE } from "../lib/api";
import { useStore } from "../store/useStore";
import { PanelMessage } from "../components/Panel";

interface EarnRow { symbol: string; type: string; date: string; eps_estimate: number | null; }

async function fetchEarnings(symbols: string[]): Promise<EarnRow[]> {
  const r = await fetch(`${API_BASE}/api/calendar/earnings?symbols=${symbols.join(",")}`);
  if (!r.ok) throw new Error(`${r.status}`);
  return r.json();
}

function daysUntil(d: string): number {
  return Math.round((new Date(d).getTime() - Date.now()) / 86400000);
}

export function CalendarPanel() {
  const { watchlist, setActiveSymbol } = useStore();
  const { data, isLoading } = useQuery({
    queryKey: ["earnings", watchlist],
    queryFn: () => fetchEarnings(watchlist),
    refetchInterval: 3600_000,
    enabled: watchlist.length > 0,
  });

  if (isLoading) return <PanelMessage>Loading earnings dates…</PanelMessage>;
  if (!data?.length) return <PanelMessage>No upcoming earnings found for your watchlist.</PanelMessage>;

  return (
    <div className="text-xs">
      <div className="border-b border-term-border px-2 py-1 text-[10px] uppercase tracking-wide text-term-dim">
        Upcoming earnings · watchlist
      </div>
      {data.map((e) => {
        const d = daysUntil(e.date);
        return (
          <div key={e.symbol} onClick={() => setActiveSymbol(e.symbol)}
            className="flex cursor-pointer items-center justify-between border-b border-term-border/30 px-2 py-1.5 hover:bg-term-head">
            <div className="flex items-center gap-2">
              <span className="font-semibold">{e.symbol}</span>
              {e.eps_estimate != null && <span className="text-[10px] text-term-dim">est EPS {e.eps_estimate}</span>}
            </div>
            <div className="text-right">
              <div className="tnum text-term-text">{e.date}</div>
              <div className={`text-[10px] ${d <= 7 ? "text-term-accent" : "text-term-dim"}`}>
                {d === 0 ? "today" : `in ${d}d`}
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
