import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { isCryptoSymbol } from "../lib/asset";
import { fmtPrice, fmtPct, deltaClass } from "../lib/format";
import { PanelMessage } from "../components/Panel";

export function TradePanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const crypto = isCryptoSymbol(symbol);
  const qc = useQueryClient();
  const [sizeMode, setSizeMode] = useState<"shares" | "dollars">("shares");
  const [qty, setQty] = useState("1");
  const [dollars, setDollars] = useState("1000");
  const [type, setType] = useState<"market" | "limit">("market");
  const [limit, setLimit] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  // retry transient failures (e.g. backend still warming up) so a brief hiccup
  // doesn't lock the panel; only a real 424 means keys are missing.
  const acct = useQuery({ queryKey: ["account"], queryFn: api.account, retry: 5, retryDelay: 1500, refetchInterval: 15000 });
  const positions = useQuery({ queryKey: ["positions"], queryFn: api.positions, retry: 3, refetchInterval: 10000 });
  const orders = useQuery({ queryKey: ["orders"], queryFn: () => api.orders(15), retry: 3, refetchInterval: 8000 });
  const quote = useQuery({
    queryKey: ["tradeQuote", symbol],
    queryFn: () => (crypto ? api.cxQuote(symbol) : api.eqQuote(symbol)),
    refetchInterval: crypto ? 5000 : 8000,
  });

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["orders"] });
    qc.invalidateQueries({ queryKey: ["positions"] });
    qc.invalidateQueries({ queryKey: ["account"] });
  };

  const place = useMutation({
    mutationFn: (side: "buy" | "sell") =>
      api.placeOrder({
        symbol, side, type,
        qty: sizeMode === "shares" ? Number(qty) : undefined,
        notional: sizeMode === "dollars" ? Number(dollars) : undefined,
        limit_price: type === "limit" ? Number(limit) : undefined,
      }),
    onSuccess: (o) => { setMsg({ ok: true, text: `${o.side.toUpperCase()} ${o.qty ?? "$" + o.notional} ${o.symbol} — ${o.status}` }); refresh(); },
    onError: (e: Error) => setMsg({ ok: false, text: e.message }),
  });
  const cancel = useMutation({ mutationFn: (id: string) => api.cancelOrder(id), onSuccess: refresh });
  const closePos = useMutation({ mutationFn: (s: string) => api.closePosition(s), onSuccess: () => { setMsg({ ok: true, text: "closing position…" }); refresh(); }, onError: (e: Error) => setMsg({ ok: false, text: e.message }) });
  const closeAll = useMutation({ mutationFn: () => api.closeAllPositions(), onSuccess: () => { setMsg({ ok: true, text: "closing all positions…" }); refresh(); } });

  if (acct.isError) {
    const keysMissing = String((acct.error as Error)?.message ?? "").includes("424");
    return <PanelMessage>{keysMissing
      ? "Alpaca keys not configured — order entry disabled."
      : "Connecting to broker… (retrying)"}</PanelMessage>;
  }

  const price = quote.data?.price ?? null;
  const bp = acct.data?.buying_power ?? 0;
  const estShares = sizeMode === "dollars" && price ? (Number(dollars) / price).toFixed(2) : qty;
  const estCost = sizeMode === "shares" && price ? Number(qty) * price : Number(dollars);
  const setPctBP = (p: number) => {
    if (sizeMode === "dollars") setDollars(String(Math.floor(bp * p)));
    else if (price) setQty(String(Math.floor((bp * p) / price)) || "1");
  };

  return (
    <div className="flex h-full flex-col p-2 text-xs">
      {/* header */}
      <div className="mb-2 flex items-center gap-2">
        <span className="rounded bg-term-up/15 px-2 py-0.5 text-[10px] font-bold text-term-up">PAPER</span>
        {crypto && <span className="rounded bg-term-accent/20 px-1.5 py-0.5 text-[9px] font-bold text-term-accent">CRYPTO</span>}
        <span className="font-bold">{symbol}</span>
        <span className="tnum text-term-dim">{fmtPrice(price)}</span>
        <span className={`tnum text-[10px] ${deltaClass(quote.data?.change_pct)}`}>{fmtPct(quote.data?.change_pct)}</span>
        <span className="ml-auto text-[10px] text-term-dim">BP ${Math.round(bp).toLocaleString()}</span>
      </div>

      {/* order ticket */}
      <div className="rounded border border-term-border bg-term-head/40 p-2">
        <div className="mb-1.5 flex items-center gap-1">
          <div className="flex overflow-hidden rounded border border-term-border text-[10px]">
            {(["shares", "dollars"] as const).map((m) => (
              <button key={m} onClick={() => setSizeMode(m)}
                className={`px-2 py-0.5 ${sizeMode === m ? "bg-term-accent text-black" : "text-term-dim"}`}>{m === "shares" ? (crypto ? "Coins" : "Shares") : "Dollars"}</button>
            ))}
          </div>
          {sizeMode === "shares" ? (
            <input value={qty} onChange={(e) => setQty(e.target.value)} className="w-20 bg-term-head px-2 py-1 outline-none" placeholder="qty" />
          ) : (
            <div className="flex items-center bg-term-head px-2 py-1"><span className="text-term-dim">$</span><input value={dollars} onChange={(e) => setDollars(e.target.value)} className="w-20 bg-transparent outline-none" placeholder="amount" /></div>
          )}
          <select value={type} onChange={(e) => setType(e.target.value as any)} className="bg-term-head px-1 py-1 outline-none">
            <option value="market">Mkt</option><option value="limit">Lmt</option>
          </select>
          {type === "limit" && <input value={limit} onChange={(e) => setLimit(e.target.value)} className="w-16 bg-term-head px-2 py-1 outline-none" placeholder="limit$" />}
        </div>
        {/* quick % of buying power */}
        <div className="mb-1.5 flex gap-1">
          {[0.1, 0.25, 0.5, 1].map((p) => (
            <button key={p} onClick={() => setPctBP(p)} className="flex-1 rounded bg-term-border/60 py-0.5 text-[10px] text-term-dim hover:text-term-text">{p * 100}%</button>
          ))}
        </div>
        <div className="mb-1.5 flex justify-between text-[10px] text-term-dim">
          <span>≈ {estShares} {crypto ? "coins" : "sh"}</span>
          <span>est {type === "limit" && limit ? `$${(Number(estShares) * Number(limit)).toLocaleString()}` : `$${Math.round(estCost).toLocaleString()}`}</span>
        </div>
        <div className="flex gap-1">
          <button onClick={() => place.mutate("buy")} disabled={place.isPending}
            className="flex-1 rounded bg-term-up/20 py-1.5 font-bold text-term-up hover:bg-term-up/35 disabled:opacity-50">BUY</button>
          <button onClick={() => place.mutate("sell")} disabled={place.isPending}
            className="flex-1 rounded bg-term-down/20 py-1.5 font-bold text-term-down hover:bg-term-down/35 disabled:opacity-50">SELL</button>
        </div>
      </div>
      {msg && <div className={`mt-1.5 text-[11px] ${msg.ok ? "text-term-up" : "text-term-down"}`}>{msg.ok ? "✓" : "✕"} {msg.text}</div>}

      {/* positions with close */}
      <div className="mt-2 flex items-center justify-between">
        <span className="text-[10px] uppercase tracking-wide text-term-dim">Positions ({positions.data?.length ?? 0})</span>
        {(positions.data?.length ?? 0) > 0 && (
          <button onClick={() => closeAll.mutate()} className="text-[10px] text-term-down hover:underline">close all</button>
        )}
      </div>
      <div className="mt-1 max-h-32 overflow-auto">
        {positions.data?.length === 0 && <div className="py-1 text-[10px] text-term-dim">No open positions.</div>}
        <table className="w-full">
          <tbody>
            {positions.data?.map((p) => (
              <tr key={p.symbol} className="border-b border-term-border/30">
                <td className="py-0.5 font-semibold">{p.symbol}</td>
                <td className="tnum text-right">{p.qty}</td>
                <td className="tnum text-right text-term-dim">{fmtPrice(p.current_price)}</td>
                <td className={`tnum text-right ${deltaClass(p.unrealized_pl_pct)}`}>{fmtPct(p.unrealized_pl_pct)}</td>
                <td className="pl-2 text-right"><button onClick={() => closePos.mutate(p.symbol)} className="rounded bg-term-down/15 px-1.5 py-0.5 text-[9px] text-term-down hover:bg-term-down/30">close</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* open orders */}
      <div className="mt-2 text-[10px] uppercase tracking-wide text-term-dim">Recent orders</div>
      <div className="mt-1 min-h-0 flex-1 overflow-auto">
        <table className="w-full">
          <tbody>
            {orders.data?.length === 0 && <tr><td className="py-1 text-[10px] text-term-dim">No orders yet.</td></tr>}
            {orders.data?.map((o) => (
              <tr key={o.id} className="border-b border-term-border/30">
                <td className={`py-0.5 ${o.side === "buy" ? "text-term-up" : "text-term-down"}`}>{o.side}</td>
                <td className="font-semibold">{o.symbol}</td>
                <td className="tnum text-right">{o.qty ?? `$${o.notional}`}</td>
                <td className="text-right text-term-dim">{o.status}</td>
                <td className="pl-2 text-right">
                  {["new", "accepted", "pending_new", "partially_filled"].includes(o.status) && (
                    <button onClick={() => cancel.mutate(o.id)} className="text-term-dim hover:text-term-down">✕</button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
