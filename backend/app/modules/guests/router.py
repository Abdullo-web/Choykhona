"""HTTP-адреса раздела «Долги гостей» (право «guest_debts»)."""
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.danger import confirm_danger
from app.core.dependencies import require_permission
from app.database import get_db
from app.modules.guests import service
from app.modules.guests.schemas import (
    GuestCreate, GuestDetailOut, GuestOut, GuestPaymentCreate, GuestsListOut, GuestUpdate,
)
from app.modules.users.models import User

router = APIRouter(prefix="/guests", tags=["Долги гостей"])
can_manage = require_permission("guest_debts")


@router.get("", response_model=GuestsListOut)
def list_guests(include_hidden: bool = Query(False), actor: User = Depends(can_manage), db: Session = Depends(get_db)):
    return service.list_guests(db, actor, include_hidden)


@router.post("", response_model=GuestOut, status_code=201)
def create_guest(data: GuestCreate, actor: User = Depends(can_manage), db: Session = Depends(get_db)):
    return service.create_guest(db, actor, data)


@router.get("/{guest_id}", response_model=GuestDetailOut)
def detail(guest_id: int, actor: User = Depends(can_manage), db: Session = Depends(get_db)):
    return service.detail(db, actor, guest_id)


@router.patch("/{guest_id}", response_model=GuestOut)
def update_guest(guest_id: int, data: GuestUpdate, actor: User = Depends(can_manage), db: Session = Depends(get_db)):
    return service.update_guest(db, actor, guest_id, data)


@router.post("/{guest_id}/payments", response_model=GuestOut, status_code=201)
def accept_payment(guest_id: int, data: GuestPaymentCreate, actor: User = Depends(can_manage),
                   db: Session = Depends(get_db)):
    return service.accept_payment(db, actor, guest_id, data)


@router.delete("/payments/{payment_id}", status_code=204)
def delete_payment(payment_id: int, actor: User = Depends(can_manage),
                   _: User = Depends(require_permission("money.delete")), _confirmed: User = Depends(confirm_danger), db: Session = Depends(get_db)):
    service.delete_payment(db, actor, payment_id)
    return Response(status_code=204)
