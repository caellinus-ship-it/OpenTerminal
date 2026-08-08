from fastapi import APIRouter, HTTPException

from app.providers import sectors

router = APIRouter(prefix="/api/sectors", tags=["sectors"])


@router.get("/heatmap")
def heatmap():
    try:
        return sectors.heatmap()
    except Exception as e:
        raise HTTPException(502, f"heatmap failed: {e}")
