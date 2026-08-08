import { API_BASE } from "./api";

export interface CryptoTick {
  symbol: string; price: number | null; open_24h: number | null;
  change_pct: number | null; best_bid: number | null; best_ask: number | null;
  volume_24h: number | null; time: string; freshness: string;
}

export interface BookChange { side: "buy" | "sell"; price: number; size: number; action: "add" | "pull"; time: string; }
export interface BookSnapshot {
  symbol: string; bids: number[][]; asks: number[][];
  best_bid: number | null; best_ask: number | null;
  spread: number | null; spread_pct: number | null;
  changes?: BookChange[]; freshness: string;
}

// Auto-reconnecting live order-book stream (Coinbase level2 → continuous depth).
export function openOrderBookStream(symbol: string, onBook: (b: BookSnapshot) => void): () => void {
  let ws: WebSocket | null = null;
  let closed = false;
  let retry: ReturnType<typeof setTimeout> | null = null;
  const url = API_BASE.replace(/^http/, "ws") + "/ws/orderbook";
  const connect = () => {
    if (closed) return;
    ws = new WebSocket(url);
    ws.onopen = () => ws?.send(JSON.stringify({ symbol }));
    ws.onmessage = (e) => { try { onBook(JSON.parse(e.data)); } catch { /* ignore */ } };
    ws.onclose = () => { if (!closed) retry = setTimeout(connect, 2000); };
    ws.onerror = () => ws?.close();
  };
  connect();
  return () => { closed = true; if (retry) clearTimeout(retry); ws?.close(); };
}

export interface Trade {
  asset: "crypto" | "equity"; symbol: string; side: "buy" | "sell";
  price: number | null; size: number | null; time: string; inferred?: boolean;
}

// Auto-reconnecting merged trade tape (time & sales) across crypto + equity.
export function openTapeStream(
  crypto: string[], equity: string[], onTrade: (t: Trade) => void
): () => void {
  let ws: WebSocket | null = null;
  let closed = false;
  let retry: ReturnType<typeof setTimeout> | null = null;
  const url = API_BASE.replace(/^http/, "ws") + "/ws/tape";
  const connect = () => {
    if (closed) return;
    ws = new WebSocket(url);
    ws.onopen = () => ws?.send(JSON.stringify({ crypto, equity }));
    ws.onmessage = (e) => { try { onTrade(JSON.parse(e.data)); } catch { /* ignore */ } };
    ws.onclose = () => { if (!closed) retry = setTimeout(connect, 2000); };
    ws.onerror = () => ws?.close();
  };
  connect();
  return () => { closed = true; if (retry) clearTimeout(retry); ws?.close(); };
}

export interface AlertEvent {
  id: number; symbol: string; op: string; threshold: number; price: number; note: string;
}

// Auto-reconnecting stream of fired price alerts.
export function openAlertStream(onAlert: (a: AlertEvent) => void): () => void {
  let ws: WebSocket | null = null;
  let closed = false;
  let retry: ReturnType<typeof setTimeout> | null = null;
  const url = API_BASE.replace(/^http/, "ws") + "/ws/alerts";
  const connect = () => {
    if (closed) return;
    ws = new WebSocket(url);
    ws.onmessage = (e) => { try { onAlert(JSON.parse(e.data)); } catch { /* ignore */ } };
    ws.onclose = () => { if (!closed) retry = setTimeout(connect, 2000); };
    ws.onerror = () => ws?.close();
  };
  connect();
  return () => { closed = true; if (retry) clearTimeout(retry); ws?.close(); };
}

// Auto-reconnecting crypto ticker stream from the backend /ws/crypto fan-out.
export function openCryptoStream(
  symbols: string[],
  onTick: (t: CryptoTick) => void
): () => void {
  let ws: WebSocket | null = null;
  let closed = false;
  let retry: ReturnType<typeof setTimeout> | null = null;

  const url = API_BASE.replace(/^http/, "ws") + "/ws/crypto";

  const connect = () => {
    if (closed) return;
    ws = new WebSocket(url);
    ws.onopen = () => ws?.send(JSON.stringify({ symbols }));
    ws.onmessage = (e) => {
      try { onTick(JSON.parse(e.data)); } catch { /* ignore */ }
    };
    ws.onclose = () => {
      if (!closed) retry = setTimeout(connect, 2000);
    };
    ws.onerror = () => ws?.close();
  };
  connect();

  return () => {
    closed = true;
    if (retry) clearTimeout(retry);
    ws?.close();
  };
}
