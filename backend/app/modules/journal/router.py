"""HTTP-адреса журнала (право «journal»): вкладки «Действия» и «Входы»."""
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_permission
from app.database import get_db
from app.modules.journal import service
from app.modules.journal.schemas import ActionOut, LoginLogOut
from app.modules.users.models import User

router = APIRouter(prefix="/journal", tags=["Журнал"])


@router.get("/actions", response_model=list[ActionOut])
def list_actions(
    date_from: date = Query(...),
    date_to: date = Query(...),
    changes_only: bool = Query(False),  # «Только удаления и изменения»
    actor: User = Depends(require_permission("journal")),
    db: Session = Depends(get_db),
):
    return service.list_actions(db, actor, date_from, date_to, changes_only)


@router.get("/logins", response_model=list[LoginLogOut])
def list_logins(
    date_from: date = Query(...),
    date_to: date = Query(...),
    actor: User = Depends(require_permission("journal")),
    db: Session = Depends(get_db),
):
    return service.list_logins(db, actor, date_from, date_to)
