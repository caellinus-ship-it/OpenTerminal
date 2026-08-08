import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { PanelMessage } from "../components/Panel";

const CATEGORIES = ["all", "markets", "crypto", "macro", "general", "regulatory"];

function relTime(iso: string | null): string {
  if (!iso) return "";
  const t = new Date(iso).getTime();
  if (Number.isNaN(t)) return "";
  const s = Math.floor((Date.now() - t) / 1000);
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.floor(s / 60)}m`;
  if (s < 86400) return `${Math.floor(s / 3600)}h`;
  return `${Math.floor(s / 86400)}d`;
}

export function NewsPanel() {
  const [cat, setCat] = useState("all");
  const [q, setQ] = useState("");
  const { data, isLoading, dataUpdatedAt, isFetching } = useQuery({
    queryKey: ["news", cat],
    queryFn: () => api.news(200, cat),
    refetchInterval: 30_000,
    refetchOnWindowFocus: true,
    refetchIntervalInBackground: true,
  });
  const [, setTick] = useState(0);
  useEffect(() => {
    const id = setInterval(() => setTick((n) => n + 1), 5000);
    return () => clearInterval(id);
  }, []);

  if (isLoading) return <PanelMessage>Loading news…</PanelMessage>;

  const ql = q.trim().toLowerCase();
  const items = (data ?? []).filter((n) =>
    !ql || n.title.toLowerCase().includes(ql) || n.tickers.some((t) => t.toLowerCase().includes(ql)));

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-1 border-b border-term-border px-2 py-1">
        <span className="flex items-center gap-1 text-[10px] font-semibold uppercase text-term-up">
          <span className={`inline-block h-1.5 w-1.5 rounded-full bg-term-up ${isFetching ? "animate-ping" : "animate-pulse"}`} />
          Live
        </span>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="filter…"
          className="ml-1 w-24 bg-term-head px-2 py-0.5 text-[10px] outline-none placeholder:text-term-dim" />
        <span className="ml-auto text-[9px] text-term-dim">{items.length} · {relTime(new Date(dataUpdatedAt).toISOString())} ago</span>
      </div>
      <div className="flex gap-1 overflow-x-auto border-b border-term-border px-2 py-1">
        {CATEGORIES.map((c) => (
          <button key={c} onClick={() => setCat(c)}
            className={`shrink-0 rounded px-1.5 py-0.5 text-[9px] uppercase ${cat === c ? "bg-term-accent text-black" : "text-term-dim hover:text-term-text"}`}>{c}</button>
        ))}
      </div>
      <div className="min-h-0 flex-1 divide-y divide-term-border/40 overflow-auto text-xs">
        {items.length === 0 && <PanelMessage>No matching headlines.</PanelMessage>}
        {items.map((n, i) => (
          <a key={i} href={n.url} target="_blank" rel="noreferrer" className="block px-2 py-1.5 hover:bg-term-head">
            <div className="flex items-center gap-2">
              <span className="shrink-0 text-[10px] text-term-accent">{n.source}</span>
              {n.tickers.map((t) => (
                <span key={t} className="rounded bg-term-border px-1 text-[9px] text-term-dim">{t}</span>
              ))}
              <span className="ml-auto shrink-0 text-[9px] text-term-dim">{relTime(n.published)}</span>
            </div>
            <div className="leading-snug">{n.title}</div>
          </a>
        ))}
      </div>
    </div>
  );
}
