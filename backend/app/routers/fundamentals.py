from fastapi import APIRouter, HTTPException

from app.providers import fundamentals

router = APIRouter(prefix="/api/fundamentals", tags=["fundamentals"])


@router.get("/{symbol}")
def statements(symbol: str):
    try:
        return fundamentals.get_statements(symbol)
    except Exception as e:
        raise HTTPException(502, f"fundamentals failed: {e}")
