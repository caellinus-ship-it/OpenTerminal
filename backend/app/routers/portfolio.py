from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.providers import portfolio, bookdiff

router = APIRouter(prefix="/api/portfolio", tags=["portfolio"])


@router.get("/model-diff")
def model_diff(horizon: int = 42, engine: str = "linear", neutralize: bool = True):
    """Where the live paper book disagrees with the factor model."""
    try:
        return bookdiff.model_diff(horizon, engine, neutralize)
    except Exception as e:
        raise HTTPException(502, f"model diff failed: {e}")


class OrderRequest(BaseModel):
    symbol: str
    side: str                       # buy | sell
    qty: float | None = None        # size by shares...
    notional: float | None = None   # ...or by dollar amount
    type: str = "market"            # market | limit
    limit_price: float | None = None
    time_in_force: str = "day"


@router.get("/account")
def account():
    if not portfolio.available():
        raise HTTPException(424, "Alpaca keys not configured")
    try:
        return portfolio.get_account()
    except Exception as e:
        raise HTTPException(502, f"account failed: {e}")


@router.get("/positions")
def positions():
    if not portfolio.available():
        raise HTTPException(424, "Alpaca keys not configured")
    try:
        return portfolio.get_positions()
    except Exception as e:
        raise HTTPException(502, f"positions failed: {e}")


@router.get("/orders")
def orders(status: str = "all", limit: int = 50):
    if not portfolio.available():
        raise HTTPException(424, "Alpaca keys not configured")
    try:
        return portfolio.get_orders(status, limit)
    except Exception as e:
        raise HTTPException(502, f"orders failed: {e}")


@router.post("/orders")
def place_order(req: OrderRequest):
    if not portfolio.available():
        raise HTTPException(424, "Alpaca keys not configured")
    try:
        return portfolio.submit_order(
            req.symbol, req.side, qty=req.qty, notional=req.notional,
            order_type=req.type, limit_price=req.limit_price,
            time_in_force=req.time_in_force)
    except Exception as e:
        raise HTTPException(400, f"order rejected: {e}")


@router.delete("/orders/{order_id}")
def cancel(order_id: str):
    if not portfolio.available():
        raise HTTPException(424, "Alpaca keys not configured")
    try:
        return portfolio.cancel_order(order_id)
    except Exception as e:
        raise HTTPException(400, f"cancel failed: {e}")


@router.delete("/positions/{symbol}")
def close_position(symbol: str, percentage: float | None = None):
    if not portfolio.available():
        raise HTTPException(424, "Alpaca keys not configured")
    try:
        return portfolio.close_position(symbol, percentage)
    except Exception as e:
        raise HTTPException(400, f"close failed: {e}")


@router.delete("/positions")
def close_all():
    if not portfolio.available():
        raise HTTPException(424, "Alpaca keys not configured")
    try:
        return portfolio.close_all_positions()
    except Exception as e:
        raise HTTPException(400, f"close-all failed: {e}")
