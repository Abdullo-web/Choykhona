"""HTTP-адрес Помощника: право «Склад», «Отчёты» или «Цены закупки». Советы — только с «Отчётами»."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import require_any_permission
from app.database import get_db
from app.modules.assistant.schemas import AssistantOut
from app.modules.assistant.service import assistant
from app.modules.users.models import User

router = APIRouter(prefix="/assistant", tags=["Помощник"])


@router.get("", response_model=AssistantOut)
def get_assistant(actor: User = Depends(require_any_permission("stock.move", "reports", "stock.prices")),
                  db: Session = Depends(get_db)):
    return assistant(db, actor)
