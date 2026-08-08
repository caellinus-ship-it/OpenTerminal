"""Liquid US universe + a disk-cached bulk price loader for research.

yfinance one-by-one is slow; `yf.download(list, ...)` is far faster. We cache
the adjusted-close + volume panel to parquet so repeated backtests are instant.
"""
from __future__ import annotations

import datetime as dt
import pandas as pd
import yfinance as yf

from app.config import DATA_DIR

# ~340 large/mid-cap liquid US names across all sectors (S&P 500 core + liquid
# mid-caps) plus benchmark ETFs. Broad enough that the cross-section is a real
# ranking problem, not a handful of mega-caps. NOTE: this is *today's* listed
# set, so a residual survivorship bias remains — surfaced in the API payload.
UNIVERSE = [
    # --- Technology / semis / software ---
    "AAPL", "MSFT", "NVDA", "AVGO", "ORCL", "CRM", "ADBE", "CSCO", "ACN", "IBM",
    "AMD", "INTC", "QCOM", "TXN", "NOW", "INTU", "AMAT", "MU", "ADI", "LRCX",
    "KLAC", "SNPS", "CDNS", "MRVL", "NXPI", "MCHP", "ON", "FTNT", "PANW", "CRWD",
    "ZS", "DDOG", "SNOW", "NET", "PLTR", "TEAM", "WDAY", "ADSK", "ANSS", "ROP",
    "MSI", "GLW", "HPQ", "HPE", "DELL", "WDC", "STX", "KEYS", "ANET", "FSLR",
    "ENPH", "TYL", "PTC", "CTSH", "IT", "GRMN", "SMCI", "TER", "SWKS", "QRVO",
    # --- Communication / media / internet ---
    "GOOGL", "GOOG", "META", "NFLX", "DIS", "CMCSA", "T", "VZ", "TMUS", "CHTR",
    "EA", "TTWO", "WBD", "OMC", "PINS", "SNAP", "RBLX", "SPOT", "UBER", "LYFT",
    "ABNB", "DASH", "BKNG", "EXPE",
    # --- Consumer discretionary / retail ---
    "AMZN", "TSLA", "HD", "LOW", "MCD", "SBUX", "NKE", "TJX", "ROST", "TGT",
    "DG", "DLTR", "BBY", "LULU", "ULTA", "YUM", "CMG", "DPZ", "MAR", "HLT",
    "GM", "F", "APTV", "LEN", "DHI", "NVR", "PHM", "ORLY", "AZO", "AAP",
    "GPC", "WHR", "RCL", "CCL", "NCLH", "EBAY", "ETSY", "W",
    # --- Consumer staples ---
    "PG", "KO", "PEP", "COST", "WMT", "MDLZ", "CL", "KMB", "GIS", "K",
    "HSY", "STZ", "KHC", "MNST", "KDP", "SYY", "ADM", "KR", "DG", "MO",
    "PM", "EL", "CLX", "CHD", "MKC", "HRL", "TSN", "CAG",
    # --- Healthcare / pharma / biotech ---
    "UNH", "JNJ", "LLY", "ABBV", "MRK", "PFE", "TMO", "ABT", "DHR", "BMY",
    "AMGN", "GILD", "CVS", "MDT", "ISRG", "SYK", "BSX", "ELV", "CI", "HUM",
    "ZTS", "REGN", "VRTX", "BIIB", "MRNA", "IDXX", "DXCM", "EW", "IQV", "RMD",
    "A", "MTD", "WST", "BDX", "BAX", "HCA", "CNC", "MCK", "COR", "CAH",
    "ALGN", "ILMN", "PODD", "HOLX", "STE",
    # --- Financials ---
    "BRK-B", "JPM", "BAC", "WFC", "GS", "MS", "C", "BLK", "SCHW", "AXP",
    "SPGI", "V", "MA", "PYPL", "CB", "PGR", "MMC", "AON", "ICE", "CME",
    "USB", "PNC", "TFC", "COF", "BK", "STT", "FITB", "HBAN", "RF", "KEY",
    "CFG", "MTB", "AIG", "MET", "PRU", "AFL", "ALL", "TRV", "FIS", "FISV",
    "GPN", "MSCI", "MCO", "NDAQ", "AJG", "WTW", "DFS", "SYF", "NTRS",
    # --- Industrials ---
    "BA", "CAT", "GE", "HON", "UPS", "RTX", "LMT", "DE", "MMM", "UNP",
    "GD", "NOC", "EMR", "ETN", "ITW", "CSX", "NSC", "FDX", "WM", "RSG",
    "PH", "ROK", "CMI", "PCAR", "GWW", "FAST", "PAYX", "ODFL", "VRSK", "EFX",
    "AME", "DOV", "XYL", "IR", "FTV", "OTIS", "CARR", "JCI", "TT", "URI",
    "PWR", "CPRT", "LHX", "TDG", "AXON", "WAB",
    # --- Energy ---
    "XOM", "CVX", "COP", "SLB", "EOG", "MPC", "PSX", "VLO", "OXY", "WMB",
    "KMI", "OKE", "HES", "DVN", "FANG", "HAL", "BKR", "TRGP", "CTRA", "MRO",
    # --- Materials ---
    "LIN", "SHW", "APD", "ECL", "FCX", "NEM", "NUE", "DOW", "DD", "PPG",
    "VMC", "MLM", "CTVA", "ALB", "IFF", "STLD", "CF", "MOS", "PKG", "IP",
    # --- Utilities ---
    "NEE", "DUK", "SO", "D", "AEP", "EXC", "SRE", "XEL", "ED", "PEG",
    "WEC", "ES", "AWK", "PCG", "EIX", "DTE", "AEE", "PPL", "CMS", "ATO",
    # --- Real estate ---
    "PLD", "AMT", "EQIX", "CCI", "PSA", "O", "SPG", "WELL", "DLR", "VICI",
    "SBAC", "AVB", "EQR", "EXR", "ARE", "INVH", "MAA", "VTR", "IRM",
    # --- Benchmarks / ETFs ---
    "SPY", "QQQ", "IWM", "DIA",
]
# de-dup while preserving order (a few tickers appear in two sector buckets)
UNIVERSE = list(dict.fromkeys(UNIVERSE))


def _path(period: str) -> str:
    return str(DATA_DIR / f"panel_{period}.pkl")


def load_panel(period: str = "10y", force: bool = False
               ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (close, volume) wide DataFrames indexed by date, columns=tickers.
    Cached to a pickle for 1 day."""
    import os
    p = _path(period)
    fresh = (os.path.exists(p) and
             dt.datetime.fromtimestamp(os.path.getmtime(p)).date() == dt.date.today())
    if fresh and not force:
        d = pd.read_pickle(p)
        return d["close"], d["volume"]

    try:
        raw = yf.download(UNIVERSE, period=period, interval="1d",
                          auto_adjust=True, group_by="column", progress=False,
                          threads=True)
        close = raw["Close"].dropna(how="all")
        volume = raw["Volume"].reindex(close.index)
        # keep only tickers with a near-full history
        good = [c for c in close.columns if close[c].notna().mean() > 0.6]
        close, volume = close[good], volume[good]
        if close.empty:
            raise RuntimeError("yfinance returned no usable rows for the universe")
    except Exception:
        # Yahoo hiccup/rate-limit: fall back to yesterday's cached panel (still
        # usable for a walk-forward model) rather than 502ing every quant panel.
        if os.path.exists(p):
            d = pd.read_pickle(p)
            return d["close"], d["volume"]
        raise
    pd.to_pickle({"close": close, "volume": volume}, p)
    return close, volume


# Defensive / diversifying assets for the multi-asset overlay. These are the
# streams that historically rally (or at least hold) when equities sell off —
# long & intermediate Treasuries, gold, broad commodities, T-bills (cash proxy).
# Held only when the equity book de-risks AND the asset is itself in an uptrend
# (dual-momentum gate), so 2022 (stocks AND bonds down) doesn't trap us in them.
DEFENSIVE = ["TLT", "IEF", "GLD", "DBC", "SHY", "BIL", "UUP"]


def load_defensive(period: str = "10y", force: bool = False
                   ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(close, volume) for the defensive-asset sleeve, cached separately from the
    equity cross-section so it never pollutes the stock ranking."""
    import os
    p = str(DATA_DIR / f"defensive_{period}.pkl")
    fresh = (os.path.exists(p) and
             dt.datetime.fromtimestamp(os.path.getmtime(p)).date() == dt.date.today())
    if fresh and not force:
        d = pd.read_pickle(p)
        return d["close"], d["volume"]
    try:
        raw = yf.download(DEFENSIVE, period=period, interval="1d", auto_adjust=True,
                          group_by="column", progress=False, threads=True)
        close = raw["Close"].dropna(how="all")
        volume = raw["Volume"].reindex(close.index)
        good = [c for c in close.columns if close[c].notna().mean() > 0.6]
        close, volume = close[good], volume[good]
        if close.empty:
            raise RuntimeError("yfinance returned no usable rows for the defensive sleeve")
    except Exception:
        if os.path.exists(p):
            d = pd.read_pickle(p)
            return d["close"], d["volume"]
        raise
    pd.to_pickle({"close": close, "volume": volume}, p)
    return close, volume


# Cross-asset basket for a time-series-momentum / managed-futures trend sleeve.
# Diversified across equities, rates/credit, commodities, FX and real estate — the
# universe trend-following actually trades. This is a genuinely uncorrelated return
# stream vs the equity cross-section (it can go SHORT and is "crisis alpha").
TREND = [
    "SPY", "QQQ", "IWM", "EFA", "EEM",          # equity indices (US, intl, EM)
    "TLT", "IEF", "SHY", "LQD", "HYG", "TIP",   # rates + credit
    "GLD", "SLV", "DBC", "USO", "DBA",          # commodities
    "UUP", "FXE", "FXY",                         # FX / dollar
    "VNQ",                                        # real estate
]


def load_trend(period: str = "10y", force: bool = False
               ) -> pd.DataFrame:
    """Adjusted-close panel for the cross-asset trend universe, cached separately."""
    import os
    p = str(DATA_DIR / f"trend_{period}.pkl")
    fresh = (os.path.exists(p) and
             dt.datetime.fromtimestamp(os.path.getmtime(p)).date() == dt.date.today())
    if fresh and not force:
        return pd.read_pickle(p)
    try:
        raw = yf.download(TREND, period=period, interval="1d", auto_adjust=True,
                          group_by="column", progress=False, threads=True)
        close = raw["Close"].dropna(how="all")
        good = [c for c in close.columns if close[c].notna().mean() > 0.6]
        close = close[good]
        if close.empty:
            raise RuntimeError("yfinance returned no usable rows for the trend universe")
    except Exception:
        if os.path.exists(p):
            return pd.read_pickle(p)
        raise
    pd.to_pickle(close, p)
    return close


def load_sectors(force: bool = False) -> dict[str, str]:
    """Map each universe ticker → GICS sector (via yfinance), cached to pickle.
    Used to sector-neutralise the model signal so it isn't just a sector bet."""
    import os
    p = str(DATA_DIR / "sectors.pkl")
    if os.path.exists(p) and not force:
        return pd.read_pickle(p)
    out: dict[str, str] = {}
    for t in UNIVERSE:
        try:
            info = yf.Ticker(t).info
            out[t] = info.get("sector") or "ETF/Other"
        except Exception:
            out[t] = "ETF/Other"
    pd.to_pickle(out, p)
    return out


def liquidity_mask(close: pd.DataFrame, volume: pd.DataFrame,
                   adv_window: int = 20, min_dollar_vol: float = 5e6
                   ) -> pd.DataFrame:
    """Boolean date×ticker mask: True where the name's trailing `adv_window`-day
    average dollar volume clears `min_dollar_vol`. Used to keep the cross-section
    tradable (drop illiquid names *as of each day*, point-in-time)."""
    dollar_vol = (close * volume).rolling(adv_window, min_periods=adv_window // 2).mean()
    return dollar_vol >= min_dollar_vol
