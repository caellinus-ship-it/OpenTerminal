from fastapi import APIRouter, HTTPException

from app.providers import dividends

router = APIRouter(prefix="/api/dividends", tags=["dividends"])


@router.get("/{symbol}")
def by_symbol(symbol: str):
    try:
        return dividends.dividends(symbol)
    except Exception as e:
        raise HTTPException(502, f"dividends failed: {e}")
