from fastapi import APIRouter, HTTPException, Query

from app.providers import equities

router = APIRouter(prefix="/api/equities", tags=["equities"])


@router.get("/quote/{symbol}")
def quote(symbol: str):
    try:
        return equities.get_quote(symbol)
    except Exception as e:
        raise HTTPException(502, f"quote failed: {e}")


@router.get("/quotes")
def quotes(symbols: str = Query(..., description="comma-separated tickers")):
    out = []
    for s in [x.strip() for x in symbols.split(",") if x.strip()]:
        try:
            out.append(equities.get_quote(s))
        except Exception:
            continue
    return out


@router.get("/bars/{symbol}")
def bars(symbol: str, interval: str = "1d"):
    try:
        return equities.get_bars(symbol, interval)
    except Exception as e:
        raise HTTPException(502, f"bars failed: {e}")


@router.get("/overview/{symbol}")
def overview(symbol: str):
    try:
        return equities.get_overview(symbol)
    except Exception as e:
        raise HTTPException(502, f"overview failed: {e}")


@router.get("/orderbook/{symbol}")
def orderbook(symbol: str):
    try:
        return equities.get_orderbook(symbol)
    except Exception as e:
        raise HTTPException(502, f"orderbook failed: {e}")


@router.get("/book-summary")
def book_summary(symbols: str = Query(..., description="comma-separated tickers")):
    syms = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    try:
        return equities.book_summary(syms)
    except Exception as e:
        raise HTTPException(502, f"book summary failed: {e}")
