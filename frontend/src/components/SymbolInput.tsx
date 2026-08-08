import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";

const DROPDOWN_W = 256; // w-64

// Search bar with a live autocomplete dropdown of matching tickers/names.
export function SymbolInput({
  value, onChange, width = "w-24", asset = "equity", clearOnSelect = false, placeholder = "search…",
}: { value: string; onChange: (s: string) => void; width?: string; asset?: "equity" | "crypto" | "all"; clearOnSelect?: boolean; placeholder?: string }) {
  const [draft, setDraft] = useState(value);
  const [open, setOpen] = useState(false);
  const [hi, setHi] = useState(0);
  const [alignRight, setAlignRight] = useState(false);
  const boxRef = useRef<HTMLDivElement>(null);

  useEffect(() => setDraft(value), [value]);

  // when opening, flip the dropdown to the right edge if it would clip off-screen
  useEffect(() => {
    if (!open || !boxRef.current) return;
    const rect = boxRef.current.getBoundingClientRect();
    setAlignRight(rect.left + DROPDOWN_W > window.innerWidth - 8);
  }, [open]);

  // debounce the query a touch
  const [q, setQ] = useState("");
  useEffect(() => {
    const t = setTimeout(() => setQ(draft), 130);
    return () => clearTimeout(t);
  }, [draft]);

  const { data: results = [] } = useQuery({
    queryKey: ["search", asset, q],
    queryFn: () => api.search(q, asset, 12),
    enabled: open && q.trim().length > 0 && q.trim() !== value,
    staleTime: 60_000,
  });

  useEffect(() => setHi(0), [results]);

  // close on outside click
  useEffect(() => {
    const onDoc = (e: MouseEvent) => {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, []);

  const pick = (sym: string) => {
    onChange(sym);
    setDraft(clearOnSelect ? "" : sym);
    setOpen(false);
  };

  return (
    <div ref={boxRef} className="no-drag relative">
      <input
        value={draft}
        onFocus={() => setOpen(true)}
        onChange={(e) => { setDraft(e.target.value.toUpperCase()); setOpen(true); }}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") { e.preventDefault(); setHi((h) => Math.min(h + 1, results.length - 1)); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setHi((h) => Math.max(h - 1, 0)); }
          else if (e.key === "Enter") {
            e.preventDefault();
            if (results[hi]) pick(results[hi].symbol);
            else if (draft.trim()) pick(draft.trim().toUpperCase());
          } else if (e.key === "Escape") { setOpen(false); setDraft(value); }
        }}
        spellCheck={false}
        placeholder={placeholder}
        className={`${width} rounded bg-term-head px-1.5 py-0.5 text-xs font-bold uppercase tracking-wide text-term-text outline-none focus:ring-1 focus:ring-term-accent`}
        title="Search ticker or company name"
      />
      {open && results.length > 0 && (
        <div className={`absolute top-full z-50 mt-0.5 max-h-64 w-64 overflow-auto rounded border border-term-border bg-term-panel shadow-2xl ${alignRight ? "right-0" : "left-0"}`}>
          {results.map((r, i) => (
            <button
              key={r.symbol}
              onMouseDown={(e) => { e.preventDefault(); pick(r.symbol); }}
              onMouseEnter={() => setHi(i)}
              className={`flex w-full items-center justify-between gap-2 px-2 py-1 text-left ${i === hi ? "bg-term-head" : ""}`}
            >
              <span className="flex shrink-0 items-center gap-1">
                {(r as any).asset === "crypto" && <span className="rounded bg-term-accent/20 px-1 text-[8px] text-term-accent">CX</span>}
                <span className="text-xs font-bold text-term-text">{r.symbol}</span>
              </span>
              <span className="truncate text-[10px] text-term-dim">{r.name}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
