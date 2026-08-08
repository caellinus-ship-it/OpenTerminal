from fastapi import APIRouter

from app.config import get_settings

router = APIRouter(prefix="/api/system", tags=["system"])
_S = get_settings()


@router.get("/health")
def health():
    return {"status": "ok", "service": "openterminal-backend"}


@router.get("/status")
def status():
    """Which providers are configured -> frontend grays out panels lacking keys."""
    return {
        "providers": _S.configured_keys(),
        "alpaca_paper": _S.alpaca_paper,
        "version": "0.1.0",
    }
