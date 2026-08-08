from fastapi import APIRouter, HTTPException

from app.providers import backtest

router = APIRouter(prefix="/api/backtest", tags=["backtest"])


@router.get("/sma/{symbol}")
def sma_crossover(symbol: str, fast: int = 20, slow: int = 50, capital: float = 10000):
    if fast >= slow:
        raise HTTPException(400, "fast period must be < slow period")
    try:
        return backtest.run_sma_crossover(symbol, fast, slow, capital)
    except Exception as e:
        raise HTTPException(502, f"backtest failed: {e}")
