from fastapi import APIRouter, HTTPException

from app.providers import insiders

router = APIRouter(prefix="/api/insiders", tags=["insiders"])


@router.get("/{symbol}")
def by_symbol(symbol: str):
    try:
        return insiders.insiders(symbol)
    except Exception as e:
        raise HTTPException(502, f"insiders failed: {e}")
