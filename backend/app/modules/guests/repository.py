"""Работа с таблицами гостей и их оплат. Всё — внутри своей чайханы."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.guests.models import Guest, GuestPayment


class GuestRepository:
    def __init__(self, db: Session):
        self.db = db

    def list(self, tenant_id: int, include_hidden: bool) -> list[Guest]:
        query = select(Guest).where(Guest.tenant_id == tenant_id)
        if not include_hidden:
            query = query.where(Guest.is_active.is_(True))
        return list(self.db.scalars(query.order_by(Guest.name)))

    def get(self, tenant_id: int, guest_id: int) -> Guest | None:
        return self.db.scalar(select(Guest).where(Guest.id == guest_id, Guest.tenant_id == tenant_id))

    def add(self, guest: Guest) -> Guest:
        self.db.add(guest)
        self.db.flush()
        return guest


class GuestPaymentRepository:
    def __init__(self, db: Session):
        self.db = db

    def totals(self, tenant_id: int) -> dict[int, int]:
        query = (
            select(GuestPayment.guest_id, func.sum(GuestPayment.amount))
            .where(GuestPayment.tenant_id == tenant_id)
            .group_by(GuestPayment.guest_id)
        )
        return {row[0]: int(row[1]) for row in self.db.execute(query)}

    def for_guest(self, guest_id: int) -> list[GuestPayment]:
        query = select(GuestPayment).where(GuestPayment.guest_id == guest_id)
        return list(self.db.scalars(query.order_by(GuestPayment.date, GuestPayment.id)))

    def get(self, tenant_id: int, payment_id: int) -> GuestPayment | None:
        return self.db.scalar(
            select(GuestPayment).where(GuestPayment.id == payment_id, GuestPayment.tenant_id == tenant_id)
        )

    def linked_transaction_ids(self, transaction_ids: list[int]) -> set[int]:
        if not transaction_ids:
            return set()
        query = select(GuestPayment.transaction_id).where(GuestPayment.transaction_id.in_(transaction_ids))
        return set(self.db.scalars(query))

    def add(self, payment: GuestPayment) -> GuestPayment:
        self.db.add(payment)
        self.db.flush()
        return payment

    def delete(self, payment: GuestPayment) -> None:
        self.db.delete(payment)
