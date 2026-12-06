"""Правила смены кассира — как в настоящей чайхане:
- Утром «Открыть смену»: кассир пишет, сколько денег в кассе (например, 3000). Прошлое не тянем.
- Пока смена открыта, программа считает только её: было в начале + наличные пришли − ушли = должно быть в кассе.
- Вечером «Закрыть смену»: насчитали → недостача / излишек; разницу можно записать в «Деньги».
- Одна касса — одна открытая смена. Открыть новую можно только после закрытия."""
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.core.business_dates import today_for
from app.core.dependencies import has_permission
from app.modules.categories.models import Category
from app.modules.journal.actions import log_action
from app.modules.money.models import Transaction
from app.modules.money.repository import TransactionRepository
from app.modules.sales.models import CREDIT, STAFF, Sale
from app.modules.shifts.models import CLOSED, OPEN, ShiftClose
from app.modules.shifts.schemas import CloseIn, CurrentOut, MethodSum, OpenIn, ShiftOut
from app.modules.tenants.models import Tenant
from app.modules.users.models import User

CASH = "cash"


def other_category(db: Session, tenant_id: int, type_: str) -> Category:
    """«Прочий доход» / «Прочий расход» (если переименовали — любая подходящая категория)."""
    name = "Прочий доход" if type_ == "income" else "Прочий расход"
    query = select(Category).where(Category.tenant_id == tenant_id, Category.type == type_)
    return db.scalar(query.where(Category.name_ru == name)) or db.scalar(query.order_by(Category.position.desc()))


def _sees_cash(actor: User) -> bool:
    """Цифры кассы (было, должно быть, недостача) — владельцу и тем, кто видит все операции.
    Кассир закрывает смену «вслепую»: пересчитал и вписал — так цифру не подгонишь."""
    return has_permission(actor, "money.view_all")


def _masked(out: ShiftOut) -> ShiftOut:
    return out.model_copy(update={"opening": None, "expected": None, "difference": None, "written": False})


def _out(s: ShiftClose) -> ShiftOut:
    closed_at = s.closed_at or (s.created_at if s.status == CLOSED and s.opened_by is None else None)
    return ShiftOut(
        id=s.id, date=s.date, opened_at=s.created_at if s.opened_by else None,
        opened_by_name=s.opener.name if s.opener else None, closed_at=closed_at,
        closed_by_name=s.author.name if s.author else None, opening=s.opening, expected=s.expected, counted=s.counted,
        difference=s.counted - s.expected if s.counted is not None and s.expected is not None else None,
        comment=s.comment, written=s.transaction_id is not None)


def open_shift_of(db: Session, tenant_id: int, lock: bool = False) -> ShiftClose | None:
    query = select(ShiftClose).where(ShiftClose.tenant_id == tenant_id, ShiftClose.status == OPEN)
    if lock:
        query = query.with_for_update(of=ShiftClose)
    return db.scalar(query.order_by(ShiftClose.id.desc()).limit(1))


def _cash_since(db: Session, tenant_id: int, since: datetime) -> tuple[int, int]:
    """Наличные, записанные после открытия смены: (пришло, ушло)."""
    rows = dict(db.execute(select(Transaction.type, func.coalesce(func.sum(Transaction.amount), 0)).where(
        Transaction.tenant_id == tenant_id, Transaction.method == CASH, Transaction.created_at >= since)
        .group_by(Transaction.type)).all())
    return int(rows.get("income", 0)), int(rows.get("expense", 0))


def cash_in_register(db: Session, tenant_id: int) -> int | None:
    """Сколько наличных должно быть в кассе сейчас. Смена не открыта — None (не знаем, кассу не считаем)."""
    shift = open_shift_of(db, tenant_id)
    if not shift:
        return None
    came, went = _cash_since(db, tenant_id, shift.created_at)
    return (shift.opening or 0) + came - went


def current(db: Session, actor: User) -> CurrentOut:
    shift = open_shift_of(db, actor.tenant_id)
    if not shift:
        return CurrentOut(open=False, full=_sees_cash(actor))
    if not _sees_cash(actor):
        return CurrentOut(open=True, full=False, id=shift.id, opened_at=shift.created_at,
                          opened_by_name=shift.opener.name if shift.opener else None)
    came, went = _cash_since(db, actor.tenant_id, shift.created_at)
    real = (Sale.tenant_id == actor.tenant_id, Sale.created_at >= shift.created_at, Sale.kind.not_in([STAFF, CREDIT]))
    sales = db.execute(select(func.count(), func.coalesce(func.sum(Sale.total), 0)).where(*real)).one()
    by_method = db.execute(select(Sale.method, func.coalesce(func.sum(Sale.total), 0)).where(*real)
                           .group_by(Sale.method)).all()
    return CurrentOut(open=True, id=shift.id, opened_at=shift.created_at,
                      opened_by_name=shift.opener.name if shift.opener else None, opening=shift.opening or 0,
                      cash_in=came, cash_out=went, expected=(shift.opening or 0) + came - went,
                      sales_count=sales[0], revenue=int(sales[1]),
                      by_method=[MethodSum(method=m, amount=int(a)) for m, a in by_method if m])


def open_shift(db: Session, actor: User, data: OpenIn) -> CurrentOut:
    db.scalar(select(Tenant.id).where(Tenant.id == actor.tenant_id).with_for_update())  # два кассира сразу — одна смена
    if open_shift_of(db, actor.tenant_id):
        raise AppError(409, "shift_already_open")
    shift = ShiftClose(tenant_id=actor.tenant_id, status=OPEN, date=today_for(actor), opened_by=actor.id,
                       opening=data.opening, comment=data.comment.strip())
    db.add(shift)
    log_action(db, actor, "shift_open", {"opening": data.opening}, change=False)
    db.commit()
    return current(db, actor)


def close_shift(db: Session, actor: User, data: CloseIn) -> ShiftOut:
    shift = open_shift_of(db, actor.tenant_id, lock=True)
    if not shift:
        raise AppError(422, "shift_not_open")
    came, went = _cash_since(db, actor.tenant_id, shift.created_at)
    expected = (shift.opening or 0) + came - went
    now = datetime.now(timezone.utc)
    shift.status, shift.closed_at, shift.author_id = CLOSED, now, actor.id
    shift.expected, shift.counted = expected, data.counted
    if data.comment.strip():
        shift.comment = " · ".join(filter(None, [shift.comment, data.comment.strip()]))[:200]
    diff = data.counted - expected
    if data.write_difference and diff and _sees_cash(actor):  # кассир разницы не видит — записывает владелец
        type_ = "income" if diff > 0 else "expense"
        category = other_category(db, actor.tenant_id, type_)
        word = "излишек" if diff > 0 else "недостача"
        note = f"Закрытие смены: {word} кассы" + (f" · {shift.comment}" if shift.comment else "")
        t = TransactionRepository(db).add(Transaction(
            tenant_id=actor.tenant_id, type=type_, amount=abs(diff), category_id=category.id, method=CASH,
            date=today_for(actor), author_id=actor.id, comment=note[:200]))
        shift.transaction_id = t.id
    log_action(db, actor, "shift_close", {"expected": expected, "counted": data.counted, "difference": diff,
                                          "comment": shift.comment or None,
                                          "written": shift.transaction_id is not None}, change=False)
    db.commit()
    db.refresh(shift)
    return _out(shift) if _sees_cash(actor) else _masked(_out(shift))


def list_shifts(db: Session, actor: User, limit: int = 30) -> list[ShiftOut]:
    """Закрытые смены, новые сверху. С правом «Видеть все операции» — все; иначе только свои."""
    query = select(ShiftClose).where(ShiftClose.tenant_id == actor.tenant_id, ShiftClose.status == CLOSED)
    if not has_permission(actor, "money.view_all"):
        query = query.where((ShiftClose.author_id == actor.id) | (ShiftClose.opened_by == actor.id))
    order = func.coalesce(ShiftClose.closed_at, ShiftClose.created_at).desc()
    rows = [_out(s) for s in db.scalars(query.order_by(order, ShiftClose.id.desc()).limit(limit))]
    return rows if _sees_cash(actor) else [_masked(r) for r in rows]
