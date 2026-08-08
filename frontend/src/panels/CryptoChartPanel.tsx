import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, type BarSet } from "../lib/api";
import { usePanelCrypto } from "../store/useStore";
import { openCryptoStream } from "../lib/ws";
import { PriceChart } from "../components/PriceChart";

const INTERVALS = ["1m", "5m", "15m", "1h", "6h", "1d"];

export function CryptoChartPanel({ panelId }: { panelId?: string }) {
  const [product] = usePanelCrypto(panelId);
  const [interval, setInterval] = useState("1h");
  const [livePrice, setLivePrice] = useState<number | null>(null);

  const { data } = useQuery<BarSet>({
    queryKey: ["cxBars", product, interval],
    queryFn: () => api.cxBars(product, interval),
    refetchInterval: 15000,
  });

  // live last-candle updates from the Coinbase WS stream
  useEffect(() => {
    setLivePrice(null);
    const stop = openCryptoStream([product], (t) => {
      if (t.symbol === product && t.price != null) setLivePrice(t.price);
    });
    return stop;
  }, [product]);

  return (
    <PriceChart
      bars={data?.bars}
      symbol={product}
      freshness={data?.freshness}
      source={data?.source}
      interval={interval}
      intervals={INTERVALS}
      onInterval={setInterval}
      livePrice={livePrice}
    />
  );
}
