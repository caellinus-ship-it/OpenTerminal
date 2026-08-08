from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.alerts.engine import list_alerts, add_alert, remove_alert

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


class AlertRequest(BaseModel):
    symbol: str
    op: str               # above | below
    threshold: float
    asset: str = "equity"  # equity | crypto
    note: str = ""


@router.get("")
def all_alerts():
    return list_alerts()


@router.post("")
def create(req: AlertRequest):
    try:
        return add_alert(req.symbol, req.op, req.threshold, req.asset, req.note)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.delete("/{alert_id}")
def delete(alert_id: int):
    return remove_alert(alert_id)
