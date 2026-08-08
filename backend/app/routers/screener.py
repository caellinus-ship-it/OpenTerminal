from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.providers import screener

router = APIRouter(prefix="/api/screener", tags=["screener"])


class ScreenRequest(BaseModel):
    sector: str | None = None
    mcap_min: float | None = None
    mcap_max: float | None = None
    pe_min: float | None = None
    pe_max: float | None = None
    div_min: float | None = None
    chg_min: float | None = None
    chg_max: float | None = None
    sort_by: str = "market_cap"
    desc: bool = True


@router.post("")
def run(req: ScreenRequest):
    try:
        f = req.model_dump()
        return screener.screen(f, req.sort_by, req.desc)
    except Exception as e:
        raise HTTPException(502, f"screen failed: {e}")
