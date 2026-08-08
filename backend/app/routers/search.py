from fastapi import APIRouter, HTTPException

from app.providers import search

router = APIRouter(prefix="/api/search", tags=["search"])


@router.get("")
def symbol_search(q: str, asset: str = "equity", limit: int = 12):
    try:
        return search.search(q, asset, limit)
    except Exception as e:
        raise HTTPException(502, f"search failed: {e}")
