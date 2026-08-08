from fastapi import APIRouter, HTTPException

from app.providers import markets

router = APIRouter(prefix="/api/markets", tags=["markets"])


@router.get("/movers")
def movers():
    try:
        return markets.movers()
    except Exception as e:
        raise HTTPException(502, f"movers failed: {e}")


@router.get("/overview")
def overview():
    try:
        return markets.overview()
    except Exception as e:
        raise HTTPException(502, f"overview failed: {e}")
