from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.providers import copilot

router = APIRouter(prefix="/api/copilot", tags=["copilot"])


class Msg(BaseModel):
    role: str                      # user | assistant
    content: str


class ChatRequest(BaseModel):
    # Full running conversation; the panel owns history so the backend stays
    # stateless like every other endpoint here.
    messages: list[Msg] = Field(default_factory=list, max_length=40)


@router.get("/status")
def status():
    return {"available": copilot.available(), "model": copilot.MODEL}


@router.post("/chat")
def chat(req: ChatRequest):
    if not req.messages:
        raise HTTPException(400, "messages is empty")
    try:
        return copilot.chat([m.model_dump() for m in req.messages])
    except Exception as e:
        raise HTTPException(502, f"copilot failed: {e}")
