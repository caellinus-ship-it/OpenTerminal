from fastapi import APIRouter, HTTPException, Query

from app.providers import correlation

router = APIRouter(prefix="/api/correlation", tags=["correlation"])


@router.get("")
def matrix(symbols: str = Query(..., description="comma-separated tickers"),
           lookback: int = 90):
    syms = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    if len(syms) < 2:
        raise HTTPException(400, "need at least 2 symbols")
    try:
        return correlation.matrix(syms, lookback)
    except Exception as e:
        raise HTTPException(502, f"correlation failed: {e}")
