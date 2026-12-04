"""Правила закрытия смены. «Должно быть» = баланс наличных за всё время (доходы − расходы наличными).
Разница = насчитали − должно быть. По желанию её записывают в «Деньги»: недостача → «Прочий расход»,
излишек → «Прочий доход» — тогда баланс кассы снова совпадает с тем, что лежит в ящике."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.business_dates import today_for
from app.core.dependencies import has_permission
from app.modules.categories.models import Category
from app.modules.journal.actions import log_action
from app.modules.money.models import Transaction
from app.modules.money.repository import TransactionRepository
from app.modules.sales.models import CREDIT, STAFF, Sale
from app.modules.shifts.models import ShiftClose
from app.modules.shifts.schemas import MethodSum, PreviewOut, ShiftIn, ShiftOut
from app.modules.users.models import User

CASH = "cash"


def other_category(db: Session, tenant_id: int, type_: str) -> Category:
    """«Прочий доход» / «Прочий расход» (если переименовали — любая подходящая категория)."""
    name = "Прочий доход" if type_ == "income" else "Прочий расход"
    query = select(Category).where(Category.tenant_id == tenant_id, Category.type == type_)
    return db.scalar(query.where(Category.name_ru == name)) or db.scalar(query.order_by(Category.position.desc()))


def _out(s: ShiftClose) -> ShiftOut:
    return ShiftOut(id=s.id, date=s.date, created_at=s.created_at, author_name=s.author.name, expected=s.expected,
                    counted=s.counted, difference=s.counted - s.expected, comment=s.comment,
                    written=s.transaction_id is not None)


def _last(db: Session, actor: User) -> ShiftClose | None:
    return db.scalar(select(ShiftClose).where(ShiftClose.tenant_id == actor.tenant_id)
                     .order_by(ShiftClose.created_at.desc()).limit(1))


def preview(db: Session, actor: User) -> PreviewOut:
    today = today_for(actor)
    expected = TransactionRepository(db).balances(actor.tenant_id).get(CASH, 0)
    sales = db.execute(select(func.count(), func.coalesce(func.sum(Sale.total), 0)).where(
        Sale.tenant_id == actor.tenant_id, Sale.date == today, Sale.kind.not_in([STAFF, CREDIT]))).one()
    by_method = db.execute(select(Sale.method, func.coalesce(func.sum(Sale.total), 0)).where(
        Sale.tenant_id == actor.tenant_id, Sale.date == today, Sale.kind.not_in([STAFF, CREDIT]))
        .group_by(Sale.method)).all()
    cash = dict(db.execute(select(Transaction.type, func.coalesce(func.sum(Transaction.amount), 0)).where(
        Transaction.tenant_id == actor.tenant_id, Transaction.date == today, Transaction.method == CASH)
        .group_by(Transaction.type)).all())
    last = _last(db, actor)
    return PreviewOut(date=today, expected_cash=expected, sales_count=sales[0], revenue=int(sales[1]),
                      by_method=[MethodSum(method=m, amount=int(a)) for m, a in by_method if m],
                      cash_in=int(cash.get("income", 0)), cash_out=int(cash.get("expense", 0)),
                      last_close=_out(last) if last else None)


def close_shift(db: Session, actor: User, data: ShiftIn) -> ShiftOut:
    today = today_for(actor)
    expected = TransactionRepository(db).balances(actor.tenant_id).get(CASH, 0)
    shift = ShiftClose(tenant_id=actor.tenant_id, date=today, author_id=actor.id, expected=expected,
                       counted=data.counted, comment=data.comment.strip())
    diff = data.counted - expected
    if data.write_difference and diff:
        type_ = "income" if diff > 0 else "expense"
        category = other_category(db, actor.tenant_id, type_)
        word = "излишек" if diff > 0 else "недостача"
        t = TransactionRepository(db).add(Transaction(
            tenant_id=actor.tenant_id, type=type_, amount=abs(diff), category_id=category.id, method=CASH,
            date=today, author_id=actor.id, comment=f"Закрытие смены: {word} кассы"))
        shift.transaction_id = t.id
    db.add(shift)
    db.flush()
    db.refresh(shift)
    log_action(db, actor, "shift_close", {"expected": expected, "counted": data.counted, "difference": diff,
                                          "written": shift.transaction_id is not None}, change=False)
    db.commit()
    return _out(shift)


def list_shifts(db: Session, actor: User, limit: int = 30) -> list[ShiftOut]:
    """С правом «Видеть все операции» — все закрытия; иначе только свои."""
    query = select(ShiftClose).where(ShiftClose.tenant_id == actor.tenant_id)
    if not has_permission(actor, "money.view_all"):
        query = query.where(ShiftClose.author_id == actor.id)
    return [_out(s) for s in db.scalars(query.order_by(ShiftClose.created_at.desc()).limit(limit))]
