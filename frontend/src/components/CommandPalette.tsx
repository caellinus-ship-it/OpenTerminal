import { useEffect, useRef, useState } from "react";
import { useStore } from "../store/useStore";

// Bloomberg-style functions. Type e.g. "AAPL DES", "BTC GP", "CPI", "US10Y".
const FUNCTIONS: Record<string, string> = {
  DES: "Overview / description",
  GP: "Chart",
  W: "Add to watchlist",
  GP_CRYPTO: "Crypto chart",
};

interface Cmd { label: string; hint: string; run: () => void; }

export function CommandPalette() {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const { setActiveSymbol, setActiveCrypto, addToWatchlist } = useStore();

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((v) => !v);
      }
      if (e.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    if (open) setTimeout(() => inputRef.current?.focus(), 10);
    else setQ("");
  }, [open]);

  const parse = (raw: string): Cmd[] => {
    const parts = raw.trim().toUpperCase().split(/\s+/);
    if (!parts[0]) return [];
    const [sym, fn] = parts;
    const cmds: Cmd[] = [];
    const CRYPTOS = ["BTC", "ETH", "SOL", "DOGE", "XRP", "ADA", "AVAX", "LINK",
      "DOT", "MATIC", "POL", "LTC", "BCH", "ATOM", "UNI", "APT", "ARB", "OP", "NEAR",
      "FIL", "ETC", "BNB", "SHIB", "PEPE", "TON"];
    const isCrypto = CRYPTOS.includes(sym) || sym.endsWith("-USD");

    if (fn === "W") {
      cmds.push({ label: `Add ${sym} to watchlist`, hint: "W", run: () => addToWatchlist(sym) });
    } else if (isCrypto || fn === "GP_CRYPTO") {
      cmds.push({ label: `${sym} crypto chart`, hint: "LIVE", run: () => setActiveCrypto(sym.includes("-") ? sym : `${sym}-USD`) });
    } else {
      cmds.push({ label: `${sym} ${fn || "DES"} · ${FUNCTIONS[fn || "DES"] || "Overview"}`, hint: fn || "DES", run: () => setActiveSymbol(sym) });
      cmds.push({ label: `Add ${sym} to watchlist`, hint: "W", run: () => addToWatchlist(sym) });
    }
    return cmds;
  };

  const cmds = parse(q);

  if (!open) {
    return (
      <button
        onClick={() => setOpen(true)}
        className="rounded border border-term-border bg-term-head px-3 py-1 text-xs text-term-dim hover:text-term-text"
      >
        ⌘K  command…
      </button>
    );
  }

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 pt-32" onClick={() => setOpen(false)}>
      <div className="w-[560px] rounded-lg border border-term-border bg-term-panel shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <input
          ref={inputRef}
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && cmds[0]) { cmds[0].run(); setOpen(false); }
          }}
          placeholder="AAPL DES   ·   BTC GP   ·   NVDA W   ·   type ticker + function"
          className="w-full bg-transparent px-4 py-3 text-sm text-term-text outline-none placeholder:text-term-dim"
        />
        <div className="max-h-72 overflow-auto border-t border-term-border">
          {cmds.length === 0 && <div className="px-4 py-3 text-xs text-term-dim">Type a ticker, then a function: DES (overview), GP (chart), W (watchlist).</div>}
          {cmds.map((c, i) => (
            <button
              key={i}
              onClick={() => { c.run(); setOpen(false); }}
              className="flex w-full items-center justify-between px-4 py-2 text-left text-sm hover:bg-term-head"
            >
              <span>{c.label}</span>
              <span className="text-[10px] text-term-accent">{c.hint}</span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
