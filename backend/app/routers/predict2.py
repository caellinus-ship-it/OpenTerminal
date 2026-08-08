from fastapi import APIRouter, HTTPException

from app.providers import ranker

router = APIRouter(prefix="/api/predict2", tags=["predict2"])


@router.get("/{symbol}")
def predict(symbol: str, horizon: int = 42, engine: str = "linear",
            neutralize: bool = True):
    try:
        return ranker.predict_symbol(symbol, horizon, engine=engine, neutralize=neutralize)
    except Exception as e:
        raise HTTPException(502, f"predict2 failed: {e}")
