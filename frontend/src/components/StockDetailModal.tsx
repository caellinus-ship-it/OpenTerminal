import { useEffect } from "react";
import { createPortal } from "react-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { fmtCompact, fmtNum, fmtPrice, fmtPct, deltaClass } from "../lib/format";
import { FreshnessBadge } from "./FreshnessBadge";

// Outbound research links for a ticker. These are the "company blurb" pages the
// user wants — each opens in the OS browser (Electron routes target=_blank to
// shell.openExternal; see electron/main.js).
function externalLinks(symbol: string, website: string | null) {
  const s = encodeURIComponent(symbol);
  const links: { label: string; url: string }[] = [
    { label: "Yahoo Finance", url: `https://finance.yahoo.com/quote/${s}` },
    { label: "Google Finance", url: `https://www.google.com/search?q=${s}+stock` },
    { label: "TradingView", url: `https://www.tradingview.com/symbols/${s}/` },
    { label: "MarketWatch", url: `https://www.marketwatch.com/investing/stock/${s.toLowerCase()}` },
    { label: "SEC EDGAR", url: `https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&ticker=${s}&type=&dateb=&owner=include&count=40` },
    { label: "Google News", url: `https://news.google.com/search?q=${s}%20stock` },
  ];
  if (website) {
    const url = website.startsWith("http") ? website : `https://${website}`;
    links.unshift({ label: "Company Site", url });
  }
  return links;
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex justify-between border-b border-term-border/40 py-1">
      <span className="text-term-dim">{k}</span>
      <span className="tnum font-medium">{v}</span>
    </div>
  );
}

export function StockDetailModal({ symbol, onClose }: { symbol: string; onClose: () => void }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const { data: ov, isLoading: ovLoading, error: ovError } = useQuery({
    queryKey: ["overview", symbol],
    queryFn: () => api.eqOverview(symbol),
  });
  const { data: q } = useQuery({
    queryKey: ["quote", symbol],
    queryFn: () => api.eqQuote(symbol),
    refetchInterval: 8000,
  });

  // Rendered into <body> via a portal: react-grid-layout puts a CSS transform on
  // each panel, which would otherwise anchor this fixed overlay to the panel (and
  // clip it) instead of the viewport.
  return createPortal(
    <div className="fixed inset-0 z-[70] flex items-start justify-center bg-black/60 pt-16" onClick={onClose}>
      <div className="w-[680px] max-w-[94vw] rounded-xl border border-term-border bg-term-panel shadow-2xl"
           onClick={(e) => e.stopPropagation()}>
        {/* header: ticker + live price */}
        <div className="flex items-center justify-between gap-2 border-b border-term-border px-4 py-3">
          <div className="flex items-baseline gap-3">
            <span className="text-lg font-bold text-term-accent">{symbol}</span>
            <span className="truncate text-sm text-term-text">{ov?.name ?? ""}</span>
          </div>
          <div className="flex items-center gap-3">
            {q && (
              <div className="flex items-baseline gap-2">
                <span className="tnum text-lg font-bold">${fmtPrice(q.price)}</span>
                <span className={`tnum text-sm font-semibold ${deltaClass(q.change_pct)}`}>
                  {q.change_pct != null && q.change_pct >= 0 ? "▲" : "▼"} {fmtPct(q.change_pct)}
                </span>
              </div>
            )}
            <button onClick={onClose} className="text-term-dim hover:text-term-text">✕</button>
          </div>
        </div>

        <div className="max-h-[72vh] overflow-auto p-4 text-xs">
          {ovLoading ? (
            <div className="py-8 text-center text-term-dim">Loading {symbol}…</div>
          ) : ovError || !ov ? (
            <div className="py-8 text-center text-term-dim">No company data for {symbol}.</div>
          ) : (
            <>
              <div className="mb-3 flex items-center justify-between">
                <div className="text-term-dim">
                  {ov.exchange ?? "—"} · {ov.sector ?? "—"}
                  {ov.industry ? ` · ${ov.industry}` : ""}
                </div>
                <FreshnessBadge f={ov.freshness} src={ov.source} />
              </div>

              <div className="grid grid-cols-2 gap-x-6">
                <div>
                  <Row k="Market Cap" v={fmtCompact(ov.market_cap)} />
                  <Row k="P/E (TTM)" v={fmtNum(ov.pe_ratio)} />
                  <Row k="EPS" v={fmtPrice(ov.eps)} />
                  <Row k="Beta" v={fmtNum(ov.beta)} />
                </div>
                <div>
                  <Row k="Div Yield" v={ov.dividend_yield ? fmtNum(ov.dividend_yield * 100) + "%" : "—"} />
                  <Row k="52w High" v={fmtPrice(ov.week52_high)} />
                  <Row k="52w Low" v={fmtPrice(ov.week52_low)} />
                  <Row k="Avg Vol" v={fmtCompact(ov.avg_volume)} />
                </div>
              </div>

              {ov.description && (
                <p className="mt-3 leading-relaxed text-term-dim">{ov.description}</p>
              )}
            </>
          )}

          {/* external research links */}
          <div className="mt-4 border-t border-term-border pt-3">
            <div className="mb-2 text-[10px] font-bold uppercase tracking-wide text-term-dim">
              Research links
            </div>
            <div className="flex flex-wrap gap-2">
              {externalLinks(symbol, ov?.website ?? null).map((l) => (
                <a key={l.label} href={l.url} target="_blank" rel="noopener noreferrer"
                   className="rounded-md border border-term-border bg-term-head px-2.5 py-1.5 text-[11px] font-semibold text-term-text hover:border-term-accent hover:text-term-accent">
                  {l.label} ↗
                </a>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>,
    document.body,
  );
}
