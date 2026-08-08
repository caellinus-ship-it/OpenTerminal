from fastapi import APIRouter, HTTPException, Query

from app.providers import calendar

router = APIRouter(prefix="/api/calendar", tags=["calendar"])


@router.get("/earnings")
def earnings(symbols: str = Query(..., description="comma-separated tickers")):
    syms = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    if not syms:
        raise HTTPException(400, "no symbols")
    try:
        return calendar.upcoming_earnings(syms)
    except Exception as e:
        raise HTTPException(502, f"calendar failed: {e}")
