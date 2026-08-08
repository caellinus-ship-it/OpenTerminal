import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useStore } from "../store/useStore";
import { fmtPrice } from "../lib/format";
import { SymbolInput } from "../components/SymbolInput";

// Coinbase-style products (BTC-USD) are crypto; everything else is an equity.
const assetOf = (sym: string): "equity" | "crypto" => (sym.includes("-") ? "crypto" : "equity");

// Tolerate "$65,000" style input — strip currency symbols / commas before parse.
const parsePrice = (s: string): number => Number(s.replace(/[$,\s]/g, ""));

export function AlertsPanel() {
  const channelSym = useStore((s) => s.channels["1"]);
  const qc = useQueryClient();
  const [op, setOp] = useState<"above" | "below">("above");
  const [threshold, setThreshold] = useState("");
  const [sym, setSym] = useState(channelSym ?? "");

  const { data } = useQuery({ queryKey: ["alerts"], queryFn: api.alerts, refetchInterval: 8000 });
  const add = useMutation({
    mutationFn: () => api.addAlert({ symbol: sym, op, threshold: parsePrice(threshold), asset: assetOf(sym) }),
    onSuccess: () => { setThreshold(""); qc.invalidateQueries({ queryKey: ["alerts"] }); },
  });
  const remove = useMutation({
    mutationFn: (id: number) => api.removeAlert(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["alerts"] }),
  });

  const parsed = parsePrice(threshold);
  const canAdd = sym.trim().length > 0 && threshold.trim().length > 0 && !Number.isNaN(parsed) && parsed > 0;
  const submit = () => { if (canAdd) add.mutate(); };

  return (
    <div className="flex h-full flex-col p-2 text-xs">
      {/* add-alert form */}
      <div className="rounded-md border border-term-border bg-term-head/40 p-2">
        <div className="mb-1.5 flex items-center gap-1.5">
          <span className="text-[10px] uppercase tracking-wide text-term-dim">Alert when</span>
          <div className="flex-1">
            <SymbolInput value={sym} onChange={setSym} asset="all" width="w-full" placeholder="search ticker…" />
          </div>
        </div>
        <div className="flex items-center gap-1.5">
          <div className="flex overflow-hidden rounded border border-term-border">
            <button
              onClick={() => setOp("above")}
              className={`px-2 py-1 ${op === "above" ? "bg-term-up/20 text-term-up" : "text-term-dim hover:text-term-text"}`}
            >≥ Above</button>
            <button
              onClick={() => setOp("below")}
              className={`px-2 py-1 ${op === "below" ? "bg-term-down/20 text-term-down" : "text-term-dim hover:text-term-text"}`}
            >≤ Below</button>
          </div>
          <input
            value={threshold}
            onChange={(e) => setThreshold(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") submit(); }}
            inputMode="decimal"
            className="w-24 rounded bg-term-head px-2 py-1 tnum outline-none focus:ring-1 focus:ring-term-accent"
            placeholder="price"
          />
          <button
            onClick={submit}
            disabled={!canAdd}
            className="ml-auto rounded bg-term-accent px-3 py-1 font-bold text-black hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-40"
          >+ Add Alert</button>
        </div>
      </div>

      {/* active alerts */}
      <div className="mt-2 min-h-0 flex-1 overflow-auto">
        {data?.length === 0 && (
          <div className="py-4 text-center text-term-dim">No alerts yet — add one above.</div>
        )}
        {data?.map((a) => (
          <div
            key={a.id}
            className={`flex items-center justify-between border-b border-term-border/30 py-1.5 ${a.triggered ? "bg-term-down/5" : ""}`}
          >
            <div className="flex items-center gap-2">
              <span className="font-semibold">{a.symbol}</span>
              <span className={a.op === "above" ? "text-term-up" : "text-term-down"}>
                {a.op === "above" ? "≥" : "≤"} {fmtPrice(a.threshold)}
              </span>
              {a.triggered ? (
                <span className="font-bold text-term-down">▲ FIRED</span>
              ) : (
                <span className="tnum text-[10px] text-term-dim">now {fmtPrice(a.last_price)}</span>
              )}
            </div>
            <button onClick={() => remove.mutate(a.id)} className="text-term-dim hover:text-term-down" title="Delete alert">✕</button>
          </div>
        ))}
      </div>
    </div>
  );
}
