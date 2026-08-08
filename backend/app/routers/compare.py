from fastapi import APIRouter, HTTPException, Query

from app.providers import compare

router = APIRouter(prefix="/api/compare", tags=["compare"])


@router.get("")
def comparison(symbols: str = Query(..., description="comma-separated tickers"),
               lookback: int = 180):
    syms = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    if len(syms) < 1:
        raise HTTPException(400, "need at least 1 symbol")
    try:
        return compare.compare(syms, lookback)
    except Exception as e:
        raise HTTPException(502, f"compare failed: {e}")
