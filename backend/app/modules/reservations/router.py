"""HTTP-адреса «Брони» и «Статистика столов» (право «Продажа»)."""
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_permission
from app.database import get_db
from app.modules.reservations import service
from app.modules.reservations.schemas import ReservationIn, ReservationOut, StatsOut, StatusIn
from app.modules.users.models import User

router = APIRouter(tags=["Брони"])
can_sell = require_permission("sales")


@router.get("/reservations", response_model=list[ReservationOut])
def list_day(day: date = Query(...), actor: User = Depends(can_sell), db: Session = Depends(get_db)):
    return service.list_day(db, actor, day)


@router.post("/reservations", response_model=ReservationOut, status_code=201)
def create(data: ReservationIn, actor: User = Depends(can_sell), db: Session = Depends(get_db)):
    return service.create(db, actor, data)


@router.put("/reservations/{rid}", response_model=ReservationOut)
def update(rid: int, data: ReservationIn, actor: User = Depends(can_sell), db: Session = Depends(get_db)):
    return service.update(db, actor, rid, data)


@router.post("/reservations/{rid}/status", response_model=ReservationOut)
def set_status(rid: int, data: StatusIn, actor: User = Depends(can_sell), db: Session = Depends(get_db)):
    return service.set_status(db, actor, rid, data)


@router.get("/table-stats", response_model=StatsOut)
def stats(days: int = Query(7, ge=1, le=90), actor: User = Depends(can_sell), db: Session = Depends(get_db)):
    return service.stats(db, actor, days)
