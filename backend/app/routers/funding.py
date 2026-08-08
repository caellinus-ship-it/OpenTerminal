from fastapi import APIRouter, HTTPException

from app.providers import funding

router = APIRouter(prefix="/api/funding", tags=["funding"])


@router.get("/rates")
def rates():
    try:
        return funding.rates()
    except Exception as e:
        raise HTTPException(502, f"funding rates failed: {e}")


@router.get("/history/{coin}")
def history(coin: str, limit: int = 60):
    try:
        return funding.history(coin, limit)
    except Exception as e:
        raise HTTPException(502, f"funding history failed: {e}")
