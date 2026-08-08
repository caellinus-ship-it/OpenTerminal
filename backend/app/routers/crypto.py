from fastapi import APIRouter, HTTPException, Query

from app.providers import crypto

router = APIRouter(prefix="/api/crypto", tags=["crypto"])


@router.get("/quote/{symbol}")
def quote(symbol: str):
    try:
        return crypto.get_quote(symbol)
    except Exception as e:
        raise HTTPException(502, f"quote failed: {e}")


@router.get("/bars/{symbol}")
def bars(symbol: str, interval: str = "1h"):
    try:
        return crypto.get_bars(symbol, interval)
    except Exception as e:
        raise HTTPException(502, f"bars failed: {e}")


@router.get("/orderbook/{symbol}")
def orderbook(symbol: str):
    try:
        return crypto.get_orderbook(symbol)
    except Exception as e:
        raise HTTPException(502, f"orderbook failed: {e}")


@router.get("/book-summary")
def book_summary(symbols: str = Query(..., description="comma-separated products")):
    syms = [s.strip() for s in symbols.split(",") if s.strip()]
    try:
        return crypto.book_summary(syms)
    except Exception as e:
        raise HTTPException(502, f"book summary failed: {e}")
