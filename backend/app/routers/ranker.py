from fastapi import APIRouter, HTTPException

from app.providers import ranker

router = APIRouter(prefix="/api/ranker", tags=["ranker"])


@router.get("")
def ranking(horizon: int = 42, engine: str = "linear", neutralize: bool = True):
    try:
        return ranker.model_ranking(horizon, engine=engine, neutralize=neutralize)
    except Exception as e:
        raise HTTPException(502, f"ranker failed: {e}")


@router.get("/backtest")
def backtest(horizon: int = 42, stop_pct: float = 3.0, engine: str = "linear",
             neutralize: bool = True):
    try:
        return ranker.backtest(horizon, stop_pct, use_model=(engine == "gbt"),
                               neutralize=neutralize)
    except Exception as e:
        raise HTTPException(502, f"ranker backtest failed: {e}")


@router.get("/diversified")
def diversified(horizon: int = 42, target_vol: float | None = None,
                neutralize: bool = True):
    try:
        return ranker.diversified_backtest(horizon, target_vol=target_vol,
                                           neutralize=neutralize)
    except Exception as e:
        raise HTTPException(502, f"diversified backtest failed: {e}")


@router.get("/risk_managed")
def risk_managed(horizon: int = 42, target_vol: float = 0.09,
                 max_leverage: float = 1.5, market_hedge: float = 0.5,
                 rf_annual: float = 0.02, engine: str = "linear",
                 neutralize: bool = True, defensive: bool = True):
    try:
        return ranker.risk_managed_backtest(
            horizon, target_vol=target_vol, max_leverage=max_leverage,
            market_hedge=market_hedge, rf_annual=rf_annual, engine=engine,
            neutralize=neutralize, defensive=defensive)
    except Exception as e:
        raise HTTPException(502, f"risk-managed backtest failed: {e}")
