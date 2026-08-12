"""Read-only views of the Alpaca paper book. No order-mutating endpoints exist."""
from fastapi import APIRouter, HTTPException

from app.providers import portfolio, bookdiff

router = APIRouter(prefix="/api/portfolio", tags=["portfolio"])


@router.get("/model-diff")
def model_diff(horizon: int = 42, engine: str = "linear", neutralize: bool = True):
    """Where the live paper book disagrees with the factor model."""
    try:
        return bookdiff.model_diff(horizon, engine, neutralize)
    except Exception as e:
        raise HTTPException(502, f"model diff failed: {e}")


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
