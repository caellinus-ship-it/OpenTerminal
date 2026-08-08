from fastapi import APIRouter, HTTPException

from app.providers import autotrader

router = APIRouter(prefix="/api/autotrader", tags=["autotrader"])


@router.get("/status")
def status():
    try:
        return autotrader.status()
    except Exception as e:
        raise HTTPException(502, f"autotrader status failed: {e}")


@router.post("/rebalance")
def rebalance(horizon: int = 42, max_positions: int = 10, dry_run: bool = True):
    try:
        return autotrader.rebalance(horizon, max_positions, dry_run)
    except Exception as e:
        raise HTTPException(502, f"autotrader rebalance failed: {e}")
