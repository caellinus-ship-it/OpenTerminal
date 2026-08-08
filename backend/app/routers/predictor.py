from fastapi import APIRouter, HTTPException

from app.providers import predictor

router = APIRouter(prefix="/api/predictor", tags=["predictor"])


@router.get("/{symbol}")
def predict(symbol: str):
    try:
        return predictor.predict(symbol)
    except Exception as e:
        raise HTTPException(502, f"predict failed: {e}")
