from fastapi import APIRouter, HTTPException

from app.providers import earnings_move as earnings_move_provider
from app.providers import options

router = APIRouter(prefix="/api/options", tags=["options"])


@router.get("/expirations/{symbol}")
def expirations(symbol: str):
    try:
        return {"symbol": symbol.upper(), "expirations": options.list_expirations(symbol)}
    except Exception as e:
        raise HTTPException(502, f"expirations failed: {e}")


@router.get("/chain/{symbol}")
def chain(symbol: str, expiration: str | None = None):
    try:
        return options.get_chain(symbol, expiration)
    except Exception as e:
        raise HTTPException(502, f"chain failed: {e}")


@router.get("/surface/{symbol}")
def surface(symbol: str, max_expirations: int = 8, min_oi: int = 10):
    try:
        return options.iv_surface(symbol, max_expirations=max_expirations,
                                  min_oi=min_oi)
    except Exception as e:
        raise HTTPException(502, f"iv surface failed: {e}")


@router.get("/gex/{symbol}")
def gex(symbol: str, expiration: str | None = None, min_oi: int = 1):
    try:
        return options.gamma_exposure(symbol, expiration, min_oi)
    except Exception as e:
        raise HTTPException(502, f"gamma exposure failed: {e}")


@router.get("/maxpain/{symbol}")
def maxpain(symbol: str, expiration: str | None = None):
    try:
        return options.max_pain(symbol, expiration)
    except Exception as e:
        raise HTTPException(502, f"max-pain failed: {e}")


@router.get("/earnings-move/{symbol}")
def earnings_move(symbol: str, lookback: int = 12):
    try:
        return earnings_move_provider.earnings_move(symbol, lookback)
    except Exception as e:
        raise HTTPException(502, f"earnings move failed: {e}")
