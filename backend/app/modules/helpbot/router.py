"""HTTP-адреса AI-помощника — для всех, кто вошёл."""
from fastapi import APIRouter, Depends

from app.core.dependencies import get_current_user
from app.modules.helpbot import service
from app.modules.helpbot.schemas import AskIn, AskOut, StatusOut
from app.modules.users.models import User

router = APIRouter(prefix="/helpbot", tags=["AI-помощник"])


@router.get("/status", response_model=StatusOut)
def status(_actor: User = Depends(get_current_user)):
    return StatusOut(ai=service.ai_enabled())


@router.post("/ask", response_model=AskOut)
def ask(data: AskIn, actor: User = Depends(get_current_user)):
    """Любой вопрос своими словами → ответ (про программу — по инструкции, с кнопками на нужные экраны)."""
    return service.ask(actor, data)
