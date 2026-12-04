"""HTTP-адреса «Закрытие смены» (право «Записывать доходы и расходы»)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import require_permission
from app.database import get_db
from app.modules.shifts import service
from app.modules.shifts.schemas import PreviewOut, ShiftIn, ShiftOut
from app.modules.users.models import User

router = APIRouter(prefix="/shifts", tags=["Закрытие смены"])
can_close = require_permission("money.create")


@router.get("/preview", response_model=PreviewOut)
def preview(actor: User = Depends(can_close), db: Session = Depends(get_db)):
    return service.preview(db, actor)


@router.post("", response_model=ShiftOut, status_code=201)
def close_shift(data: ShiftIn, actor: User = Depends(can_close), db: Session = Depends(get_db)):
    return service.close_shift(db, actor, data)


@router.get("", response_model=list[ShiftOut])
def list_shifts(actor: User = Depends(can_close), db: Session = Depends(get_db)):
    return service.list_shifts(db, actor)
