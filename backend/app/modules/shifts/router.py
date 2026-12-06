"""HTTP-адреса «Смена» (право «Записывать доходы и расходы»): открыть утром, закрыть вечером."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import require_permission
from app.database import get_db
from app.modules.shifts import service
from app.modules.shifts.schemas import CloseIn, CurrentOut, OpenIn, ShiftOut
from app.modules.users.models import User

router = APIRouter(prefix="/shifts", tags=["Смена"])
can_shift = require_permission("money.create")


@router.get("/current", response_model=CurrentOut)
def current(actor: User = Depends(can_shift), db: Session = Depends(get_db)):
    """Открытая смена: было в начале, пришло, ушло, должно быть в кассе."""
    return service.current(db, actor)


@router.post("/open", response_model=CurrentOut, status_code=201)
def open_shift(data: OpenIn, actor: User = Depends(can_shift), db: Session = Depends(get_db)):
    return service.open_shift(db, actor, data)


@router.post("/close", response_model=ShiftOut)
def close_shift(data: CloseIn, actor: User = Depends(can_shift), db: Session = Depends(get_db)):
    return service.close_shift(db, actor, data)


@router.get("", response_model=list[ShiftOut])
def list_shifts(actor: User = Depends(can_shift), db: Session = Depends(get_db)):
    return service.list_shifts(db, actor)
