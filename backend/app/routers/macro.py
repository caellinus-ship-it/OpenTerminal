from fastapi import APIRouter, HTTPException

from app.providers import macro, volregime

router = APIRouter(prefix="/api/macro", tags=["macro"])


@router.get("/vol-regime")
def vol_regime(period: str = "2y"):
    """VIX term structure — contango vs backwardation."""
    try:
        return volregime.vol_regime(period)
    except Exception as e:
        raise HTTPException(502, f"vol regime failed: {e}")


@router.get("/series/{series_id}")
def series(series_id: str, limit: int = 500):
    try:
        return macro.get_series(series_id, limit=limit)
    except Exception as e:
        raise HTTPException(502, f"series failed: {e}")


@router.get("/dashboard")
def dashboard():
    if not macro.fred_available():
        raise HTTPException(424, "FRED_API_KEY not configured")
    out = []
    for title, sid in macro.MACRO_SERIES.items():
        try:
            out.append(macro.get_series(sid, title=title, limit=120))
        except Exception:
            continue
    return out


@router.get("/yield-curve")
def yield_curve():
    try:
        return macro.get_yield_curve()
    except Exception as e:
        raise HTTPException(502, f"yield curve failed: {e}")
