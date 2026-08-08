import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, type BarSet } from "../lib/api";
import { usePanelSymbol } from "../store/useStore";
import { isCryptoSymbol, toCryptoProduct } from "../lib/asset";
import { openCryptoStream } from "../lib/ws";
import { PriceChart } from "../components/PriceChart";

const EQ_INTERVALS = ["5m", "15m", "1h", "1d", "1wk"];
const CX_INTERVALS = ["1m", "5m", "15m", "1h", "6h", "1d"];

export function ChartPanel({ panelId }: { panelId?: string }) {
  const [symbol] = usePanelSymbol(panelId);
  const crypto = isCryptoSymbol(symbol);
  const product = crypto ? toCryptoProduct(symbol) : symbol;
  const [interval, setInterval] = useState("1d");
  const [livePrice, setLivePrice] = useState<number | null>(null);

  // keep interval valid when switching asset class
  const intervals = crypto ? CX_INTERVALS : EQ_INTERVALS;
  const effInterval = intervals.includes(interval) ? interval : (crypto ? "1h" : "1d");

  const { data } = useQuery<BarSet>({
    queryKey: ["chartBars", crypto, product, effInterval],
    queryFn: () => (crypto ? api.cxBars(product, effInterval) : api.eqBars(product, effInterval)),
    refetchInterval: crypto ? 15000 : (effInterval === "1d" || effInterval === "1wk" ? 60000 : 20000),
  });

  // live last-candle updates
  const { data: eqQuote } = useQuery({
    queryKey: ["topQuote", product],
    queryFn: () => api.eqQuote(product),
    refetchInterval: 5000,
    enabled: !crypto,
  });
  useEffect(() => {
    if (!crypto) { setLivePrice(eqQuote?.price ?? null); return; }
    setLivePrice(null);
    const stop = openCryptoStream([product], (t) => {
      if (t.symbol === product && t.price != null) setLivePrice(t.price);
    });
    return stop;
  }, [crypto, product, eqQuote?.price]);

  return (
    <PriceChart
      bars={data?.bars}
      symbol={product}
      freshness={data?.freshness}
      source={data?.source}
      interval={effInterval}
      intervals={intervals}
      onInterval={setInterval}
      livePrice={livePrice}
    />
  );
}
