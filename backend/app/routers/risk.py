from fastapi import APIRouter, HTTPException

from app.providers import risk, portfolio

router = APIRouter(prefix="/api/risk", tags=["risk"])


@router.get("")
def analyze():
    if not portfolio.available():
        raise HTTPException(424, "Alpaca keys not configured")
    try:
        return risk.analyze()
    except Exception as e:
        raise HTTPException(502, f"risk analysis failed: {e}")
