from fastapi import APIRouter, HTTPException

from app.providers import forex

router = APIRouter(prefix="/api/forex", tags=["forex"])


@router.get("/grid")
def grid():
    try:
        return forex.get_grid()
    except Exception as e:
        raise HTTPException(502, f"forex grid failed: {e}")


@router.get("/bars/{pair}")
def bars(pair: str, interval: str = "1d"):
    try:
        return forex.get_bars(pair, interval)
    except Exception as e:
        raise HTTPException(502, f"forex bars failed: {e}")
