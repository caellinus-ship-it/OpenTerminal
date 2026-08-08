from fastapi import APIRouter, HTTPException

from app.providers import seasonality

router = APIRouter(prefix="/api/seasonality", tags=["seasonality"])


@router.get("/{symbol}")
def by_symbol(symbol: str):
    try:
        return seasonality.seasonality(symbol)
    except Exception as e:
        raise HTTPException(502, f"seasonality failed: {e}")
