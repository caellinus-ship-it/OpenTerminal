from fastapi import APIRouter, HTTPException

from app.providers import filings

router = APIRouter(prefix="/api/filings", tags=["filings"])


@router.get("/{symbol}")
def by_symbol(symbol: str, limit: int = 30):
    try:
        return filings.get_filings(symbol, limit)
    except Exception as e:
        raise HTTPException(502, f"filings failed: {e}")
