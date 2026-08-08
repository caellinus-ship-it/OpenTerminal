// Decide whether a symbol is a crypto product or a stock ticker.
const CRYPTO_BASES = new Set([
  "BTC", "ETH", "SOL", "XRP", "DOGE", "ADA", "AVAX", "LINK", "DOT", "MATIC", "POL",
  "LTC", "BCH", "ATOM", "UNI", "APT", "ARB", "OP", "NEAR", "FIL", "ETC",
  "BNB", "SHIB", "PEPE", "AAVE", "MKR", "ALGO", "XLM", "ICP", "HBAR", "VET",
  "SUI", "SEI", "INJ", "TIA", "RUNE", "GRT", "LDO", "IMX", "RNDR", "FTM", "TON",
]);

export function isCryptoSymbol(s: string): boolean {
  const u = s.toUpperCase();
  if (u.includes("-")) return true;             // BTC-USD style
  return CRYPTO_BASES.has(u);
}

// Normalize free-typed crypto input to a Coinbase product id (BTC -> BTC-USD).
export function toCryptoProduct(s: string): string {
  const u = s.toUpperCase().replace("/", "-");
  return u.includes("-") ? u : `${u}-USD`;
}
