from fastapi import APIRouter, HTTPException

from app.providers import audit

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("/{symbol}")
def audit_symbol(symbol: str, horizon: int = 21):
    try:
        return audit.summary(symbol, horizon)
    except Exception as e:
        raise HTTPException(502, f"audit failed: {e}")
