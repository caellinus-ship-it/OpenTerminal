import { usePanelSymbol, usePanelCrypto } from "../store/useStore";
import { isCryptoSymbol, toCryptoProduct } from "../lib/asset";
import { SymbolInput } from "./SymbolInput";

// The search bar shown in a symbol-driven panel's title bar. Reads/writes that
// panel's own symbol. "all" mode searches stocks AND crypto and routes the
// chosen symbol to the right place (used by the unified Chart panel).
export function PanelSymbolSearch({
  panelId, asset = "equity",
}: { panelId?: string; asset?: "equity" | "crypto" | "all" }) {
  const equity = usePanelSymbol(panelId);
  const crypto = usePanelCrypto(panelId);

  if (asset === "all") {
    const [symbol, set] = equity;
    const onChange = (s: string) =>
      set(isCryptoSymbol(s) ? toCryptoProduct(s) : s.toUpperCase());
    return <SymbolInput value={symbol} onChange={onChange} asset="all" width="w-24" />;
  }

  const [symbol, set] = asset === "crypto" ? crypto : equity;
  const onChange =
    asset === "crypto"
      ? (s: string) => set(toCryptoProduct(s))
      : set;
  return <SymbolInput value={symbol} onChange={onChange} asset={asset} width="w-24" />;
}
