from fastapi import APIRouter, HTTPException

from app.providers import strategy

router = APIRouter(prefix="/api/strategy", tags=["strategy"])


@router.get("/presets")
def presets():
    return [{"key": k, "name": v} for k, v in strategy.PRESETS.items()]


@router.get("/{symbol}")
def build(symbol: str, preset: str = "long_call", expiration: str | None = None):
    if preset not in strategy.PRESETS:
        raise HTTPException(400, f"unknown preset; choose from {list(strategy.PRESETS)}")
    try:
        return strategy.build(symbol, preset, expiration)
    except Exception as e:
        raise HTTPException(502, f"strategy failed: {e}")
