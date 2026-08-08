from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.providers import strategy

router = APIRouter(prefix="/api/strategy", tags=["strategy"])


class Leg(BaseModel):
    type: str                      # call | put | stock
    side: str = "long"             # long | short
    strike: float | None = None    # ignored for stock legs
    qty: int = Field(default=1, ge=1, le=100)


class CustomRequest(BaseModel):
    symbol: str
    legs: list[Leg] = Field(default_factory=list, max_length=8)
    expiration: str | None = None


@router.get("/presets")
def presets():
    return [{"key": k, "name": v} for k, v in strategy.PRESETS.items()]


# NOTE: these must stay ABOVE the `/{symbol}` catch-all below, or FastAPI
# matches "strikes" as a symbol and the route never resolves.
@router.get("/strikes/{symbol}")
def strikes(symbol: str, expiration: str | None = None):
    try:
        return strategy.strikes(symbol, expiration)
    except Exception as e:
        raise HTTPException(502, f"strikes failed: {e}")


@router.post("/custom")
def custom(req: CustomRequest):
    try:
        return strategy.build_custom(req.symbol,
                                     [l.model_dump() for l in req.legs],
                                     req.expiration)
    except Exception as e:
        raise HTTPException(502, f"custom strategy failed: {e}")


@router.get("/{symbol}")
def build(symbol: str, preset: str = "long_call", expiration: str | None = None):
    if preset not in strategy.PRESETS:
        raise HTTPException(400, f"unknown preset; choose from {list(strategy.PRESETS)}")
    try:
        return strategy.build(symbol, preset, expiration)
    except Exception as e:
        raise HTTPException(502, f"strategy failed: {e}")
