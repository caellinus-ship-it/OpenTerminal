import { useEffect, useRef, useState } from "react";
import { usePanelLink, LINK_COLORS, LINK_CHANNELS } from "../store/useStore";

// A colored dot in the panel header. Panels sharing a channel (number) share a
// symbol — e.g. link a chart to the watchlist by putting both on channel 3.
// Click to open a picker of the 10 channels (or "off" = neutral/independent).
export function PanelLinkControl({ panelId }: { panelId?: string }) {
  const [link, setLink] = usePanelLink(panelId);
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onDoc = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, []);

  return (
    <div ref={ref} className="no-drag relative">
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex items-center gap-1 rounded px-1 py-0.5 hover:bg-term-border/60"
        title={`Link channel: ${link === "off" ? "neutral (independent)" : link}`}
      >
        <span
          className="inline-block h-2.5 w-2.5 rounded-full border border-black/40"
          style={{ background: LINK_COLORS[link] }}
        />
        <span className="text-[9px] font-bold text-term-dim">{link === "off" ? "—" : link}</span>
      </button>
      {open && (
        <div className="absolute right-0 top-full z-50 mt-0.5 w-40 rounded border border-term-border bg-term-panel p-1.5 shadow-2xl">
          <div className="mb-1 grid grid-cols-5 gap-1">
            {LINK_CHANNELS.map((ch) => (
              <button
                key={ch}
                onClick={() => { setLink(ch); setOpen(false); }}
                className={`flex h-6 items-center justify-center rounded text-[10px] font-bold ${link === ch ? "ring-2 ring-white/70" : ""}`}
                style={{ background: LINK_COLORS[ch], color: "#0a0b0e" }}
                title={`Channel ${ch}`}
              >
                {ch}
              </button>
            ))}
          </div>
          <button
            onClick={() => { setLink("off"); setOpen(false); }}
            className={`flex w-full items-center justify-center gap-1 rounded border border-term-border py-1 text-[10px] text-term-dim hover:text-term-text ${link === "off" ? "ring-1 ring-white/40" : ""}`}
          >
            ⊘ Neutral (independent)
          </button>
        </div>
      )}
    </div>
  );
}
