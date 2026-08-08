import type { Freshness } from "../lib/api";

const STYLES: Record<string, string> = {
  LIVE: "bg-term-up/15 text-term-up border-term-up/30",
  "IEX-only (~2-5% vol)": "bg-yellow-500/10 text-yellow-400 border-yellow-500/30",
  "~15m DELAYED": "bg-orange-500/10 text-orange-400 border-orange-500/30",
  EOD: "bg-blue-500/10 text-blue-300 border-blue-500/30",
  UNKNOWN: "bg-term-border text-term-dim border-term-border",
};

const LABEL: Record<string, string> = {
  LIVE: "LIVE",
  "IEX-only (~2-5% vol)": "IEX ~2-5%",
  "~15m DELAYED": "~15m DELAYED",
  EOD: "EOD",
  UNKNOWN: "—",
};

export function FreshnessBadge({ f, src }: { f?: Freshness | string; src?: string }) {
  const key = (f as string) || "UNKNOWN";
  return (
    <span
      title={src ? `source: ${src}` : undefined}
      className={`px-1.5 py-0.5 rounded text-[10px] font-semibold border ${STYLES[key] ?? STYLES.UNKNOWN}`}
    >
      {LABEL[key] ?? key}
    </span>
  );
}
