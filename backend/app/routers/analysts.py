from fastapi import APIRouter, HTTPException

from app.providers import analysts

router = APIRouter(prefix="/api/analysts", tags=["analysts"])


@router.get("/{symbol}")
def by_symbol(symbol: str):
    try:
        return analysts.analysts(symbol)
    except Exception as e:
        raise HTTPException(502, f"analysts failed: {e}")
