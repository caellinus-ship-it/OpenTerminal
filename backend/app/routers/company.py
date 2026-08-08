from fastapi import APIRouter, HTTPException

from app.providers import company

router = APIRouter(prefix="/api/company", tags=["company"])


@router.get("/{symbol}/keystats")
def keystats(symbol: str):
    try:
        return company.key_stats(symbol)
    except Exception as e:
        raise HTTPException(502, f"keystats failed: {e}")


@router.get("/{symbol}/holders")
def holders(symbol: str):
    try:
        return company.holders(symbol)
    except Exception as e:
        raise HTTPException(502, f"holders failed: {e}")


@router.get("/{symbol}/earnings")
def earnings(symbol: str):
    try:
        return company.earnings(symbol)
    except Exception as e:
        raise HTTPException(502, f"earnings failed: {e}")
