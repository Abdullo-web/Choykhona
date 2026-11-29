"""Правила долгов гостей: долг = продажи в долг − оплаты; оплата идёт в доход «Выручка зала»."""
from collections import defaultdict

from sqlalchemy.orm import Session

from app.modules.journal.actions import log_action
from app.common.debts import debt_with_since
from app.common.errors import AppError
from app.core.business_dates import can_touch_day, check_date_allowed, today_for
from app.core.dependencies import has_permission
from app.modules.categories.models import CODE_HALL_REVENUE
from app.modules.categories.repository import CategoryRepository
from app.modules.guests.models import Guest, GuestPayment
from app.modules.guests.repository import GuestPaymentRepository, GuestRepository
from app.modules.guests.schemas import (
    GuestCreate, GuestDetailOut, GuestHistoryItem, GuestOut, GuestPaymentCreate, GuestsListOut, GuestUpdate,
)
from app.modules.money.models import Transaction
from app.modules.money.repository import TransactionRepository
from app.modules.sales.models import Sale
from app.modules.sales.repository import SaleRepository
from app.modules.users.models import User


def lines_text(sale: Sale, lang: str = "ru") -> str:
    """«Оши палов ×2, Оши палов ½ ×1, Чай ×1»"""
    parts = []
    for line in sale.lines:
        name = line.name_tj if lang == "tj" else line.name_ru
        parts.append(f"{name}{' ½' if line.half else ''} ×{line.qty}")
    return ", ".join(parts)


def _out(guest: Guest, sales: list[Sale], paid: int) -> GuestOut:
    debt, since = debt_with_since([(s.date, s.total) for s in sales], paid)
    return GuestOut(id=guest.id, name=guest.name, phone=guest.phone, is_active=guest.is_active,
                    debt=debt, debt_since=since)


def _get(db: Session, actor: User, guest_id: int) -> Guest:
    guest = GuestRepository(db).get(actor.tenant_id, guest_id)
    if not guest:
        raise AppError(404, "not_found")
    return guest


def _guest_out(db: Session, actor: User, guest: Guest) -> GuestOut:
    sales = SaleRepository(db).credit_sales(actor.tenant_id, guest.id)
    paid = sum(p.amount for p in GuestPaymentRepository(db).for_guest(guest.id))
    return _out(guest, sales, paid)


def list_guests(db: Session, actor: User, include_hidden: bool) -> GuestsListOut:
    by_guest = defaultdict(list)
    for sale in SaleRepository(db).credit_sales(actor.tenant_id):
        by_guest[sale.guest_id].append(sale)
    paid = GuestPaymentRepository(db).totals(actor.tenant_id)
    guests = [_out(g, by_guest[g.id], paid.get(g.id, 0))
              for g in GuestRepository(db).list(actor.tenant_id, include_hidden)]
    guests.sort(key=lambda g: (-max(g.debt, 0), g.name.lower()))
    return GuestsListOut(guests=guests, total_debt=sum(max(g.debt, 0) for g in guests))


def create_guest(db: Session, actor: User, data: GuestCreate) -> GuestOut:
    guest = GuestRepository(db).add(Guest(tenant_id=actor.tenant_id, name=data.name, phone=data.phone.strip()))
    log_action(db, actor, "guest_create", {"name": guest.name})
    db.commit()
    return _out(guest, [], 0)


def update_guest(db: Session, actor: User, guest_id: int, data: GuestUpdate) -> GuestOut:
    guest = _get(db, actor, guest_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(guest, field, value.strip() if isinstance(value, str) else value)
    log_action(db, actor, "guest_update", {"name": guest.name, "hidden": not guest.is_active})
    db.commit()
    return _guest_out(db, actor, guest)


def detail(db: Session, actor: User, guest_id: int) -> GuestDetailOut:
    guest = _get(db, actor, guest_id)
    sales = SaleRepository(db).credit_sales(actor.tenant_id, guest.id)
    payments = GuestPaymentRepository(db).for_guest(guest.id)
    can_delete = has_permission(actor, "money.delete")
    history = [
        GuestHistoryItem(kind="sale", id=s.id, date=s.date, created_at=s.created_at, lines_ru=lines_text(s),
                         lines_tj=lines_text(s, "tj"), amount=s.total, method=None, author_name=s.author.name,
                         can_delete=False)
        for s in sales
    ] + [
        GuestHistoryItem(kind="payment", id=p.id, date=p.date, created_at=p.created_at, lines_ru="", lines_tj="",
                         amount=p.amount, method=p.method, author_name=p.author.name,
                         can_delete=can_delete and can_touch_day(actor, p.date))
        for p in payments
    ]
    history.sort(key=lambda h: (h.date, h.created_at), reverse=True)
    return GuestDetailOut(guest=_out(guest, sales, sum(p.amount for p in payments)), history=history)


def accept_payment(db: Session, actor: User, guest_id: int, data: GuestPaymentCreate) -> GuestOut:
    """Гость отдал долг: доход «Выручка зала». Больше долга принять нельзя (защита от опечатки)."""
    guest = _get(db, actor, guest_id)
    current = _guest_out(db, actor, guest)
    if data.amount > current.debt:
        raise AppError(422, "payment_exceeds_debt", debt=max(current.debt, 0))
    day = data.date or today_for(actor)
    check_date_allowed(actor, day)
    category = CategoryRepository(db).get_by_code(actor.tenant_id, CODE_HALL_REVENUE)
    transaction = TransactionRepository(db).add(Transaction(
        tenant_id=actor.tenant_id, type="income", amount=data.amount, category_id=category.id, method=data.method,
        date=day, author_id=actor.id, comment=f"Долг гостя: {guest.name}",
    ))
    GuestPaymentRepository(db).add(GuestPayment(
        tenant_id=actor.tenant_id, guest_id=guest.id, amount=data.amount, method=data.method, date=day,
        author_id=actor.id, transaction_id=transaction.id,
    ))
    log_action(db, actor, "guest_payment", {"name": guest.name, "amount": data.amount, "method": data.method})
    db.commit()
    return _guest_out(db, actor, guest)


def delete_payment(db: Session, actor: User, payment_id: int) -> None:
    payments = GuestPaymentRepository(db)
    payment = payments.get(actor.tenant_id, payment_id)
    if not payment:
        raise AppError(404, "not_found")
    if not can_touch_day(actor, payment.date):
        raise AppError(403, "backdate_forbidden")
    transaction_id = payment.transaction_id
    log_action(db, actor, "guest_payment_delete", {
        "name": GuestRepository(db).get(actor.tenant_id, payment.guest_id).name, "amount": payment.amount,
        "author": payment.author.name,
    })
    payments.delete(payment)
    db.flush()
    money = TransactionRepository(db)
    money.delete(money.get(actor.tenant_id, transaction_id))
    db.commit()
