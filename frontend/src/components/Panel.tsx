import type { ReactNode } from "react";
import { useStore } from "../store/useStore";

export function Panel({
  id, title, children, headerRight, symbolControl, linkControl,
}: { id: string; title: string; children: ReactNode; headerRight?: ReactNode; symbolControl?: ReactNode; linkControl?: ReactNode }) {
  const removePanel = useStore((s) => s.removePanel);
  return (
    <div className="flex h-full flex-col overflow-hidden rounded-md border border-term-border bg-term-panel">
      {/* drag handle — the whole title bar. user-select:none (in CSS) stops
          text highlighting; react-grid-layout handles the actual drag. */}
      <div className="panel-drag flex select-none items-center justify-between gap-2 border-b border-term-border bg-term-head px-2 py-1.5">

        <div className="flex min-w-0 items-center gap-1.5">
          <span className="text-term-dim/60 leading-none" aria-hidden>⠿</span>
          <span className="truncate text-[11px] font-semibold uppercase tracking-wide text-term-dim">
            {title}
          </span>
        </div>
        <div className="flex items-center gap-1.5">
          {linkControl}
          {symbolControl}
          {headerRight}
          <button
            onClick={() => removePanel(id)}
            className="no-drag text-term-dim hover:text-term-down text-xs leading-none"
            title="Close panel"
          >
            ✕
          </button>
        </div>
      </div>
      <div className="min-h-0 flex-1 overflow-auto">{children}</div>
    </div>
  );
}

export function PanelMessage({ children }: { children: ReactNode }) {
  return (
    <div className="flex h-full items-center justify-center p-4 text-center text-xs text-term-dim">
      {children}
    </div>
  );
}
