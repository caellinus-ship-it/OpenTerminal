import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { PanelMessage } from "../components/Panel";

const FORM_COLOR: Record<string, string> = {
  "10-K": "text-term-accent", "10-Q": "text-blue-300", "8-K": "text-term-up",
  "4": "text-term-dim", "13F-HR": "text-purple-300",
};

export function FilingsPanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const { data, isLoading } = useQuery({
    queryKey: ["filings", symbol],
    queryFn: () => api.filings(symbol),
  });

  if (isLoading) return <PanelMessage>Loading filings…</PanelMessage>;
  if (!data?.cik) return <PanelMessage>No EDGAR record for {symbol}.</PanelMessage>;

  return (
    <div className="text-xs">
      <div className="border-b border-term-border px-2 py-1 text-[11px] text-term-dim">
        {data.name} · CIK {data.cik}
      </div>
      {data.filings.map((f, i) => (
        <a key={i} href={f.url} target="_blank" rel="noreferrer"
          className="flex items-center justify-between border-b border-term-border/30 px-2 py-1 hover:bg-term-head">
          <span className={`w-16 font-semibold ${FORM_COLOR[f.form] ?? "text-term-text"}`}>{f.form}</span>
          <span className="tnum text-term-dim">{f.date}</span>
        </a>
      ))}
    </div>
  );
}
