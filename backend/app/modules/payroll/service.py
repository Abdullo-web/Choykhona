"""Правила зарплаты. Видят и ведут — те, у кого право «Сотрудники и доступ».
Аванс и выдача создают расход «Зарплата» в «Деньгах» (тем же способом оплаты); удалили запись — удалится и расход."""
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.core.business_dates import check_date_allowed, today_for
from app.core.permissions import OWNER
from app.modules.categories.models import Category
from app.modules.journal.actions import log_action
from app.modules.money.models import Transaction
from app.modules.money.repository import TransactionRepository
from app.modules.payroll.models import ACCRUAL, PAID_OUT, PENALTY, PayEntry
from app.modules.payroll.schemas import EmployeeDetailOut, EmployeeOut, EntryIn, EntryOut, SalaryIn
from app.modules.shifts.service import other_category
from app.modules.users.models import User


def salary_category(db: Session, tenant_id: int) -> Category:
    query = select(Category).where(Category.tenant_id == tenant_id, Category.type == "expense")
    return db.scalar(query.where(Category.name_ru == "Зарплата")) or other_category(db, tenant_id, "expense")


def _staff(db: Session, tenant_id: int) -> list[User]:
    query = select(User).where(User.tenant_id == tenant_id, User.is_deleted.is_(False), User.role != OWNER)
    return list(db.scalars(query.order_by(User.name)))


def _sums(db: Session, tenant_id: int, since: date | None = None) -> dict[tuple[int, str], int]:
    query = select(PayEntry.user_id, PayEntry.kind, func.sum(PayEntry.amount)).where(PayEntry.tenant_id == tenant_id)
    if since:
        query = query.where(PayEntry.date >= since)
    return {(u, k): int(s) for u, k, s in db.execute(query.group_by(PayEntry.user_id, PayEntry.kind))}


def _employee(user: User, sums: dict, month: dict) -> EmployeeOut:
    accrued = sums.get((user.id, ACCRUAL), 0)
    paid = sum(sums.get((user.id, k), 0) for k in PAID_OUT)
    penalties = sums.get((user.id, PENALTY), 0)
    return EmployeeOut(user_id=user.id, name=user.name, role=user.role, salary_month=user.salary_month,
                       accrued=accrued, paid=paid, penalties=penalties, balance=accrued - penalties - paid,
                       advances_this_month=month.get((user.id, "advance"), 0))


def _month_start(actor: User) -> date:
    return today_for(actor).replace(day=1)


def list_employees(db: Session, actor: User) -> list[EmployeeOut]:
    sums, month = _sums(db, actor.tenant_id), _sums(db, actor.tenant_id, _month_start(actor))
    return [_employee(u, sums, month) for u in _staff(db, actor.tenant_id)]


def _user(db: Session, actor: User, user_id: int) -> User:
    user = db.scalar(select(User).where(User.id == user_id, User.tenant_id == actor.tenant_id, User.role != OWNER))
    if not user:
        raise AppError(404, "not_found")
    return user


def detail(db: Session, actor: User, user_id: int) -> EmployeeDetailOut:
    user = _user(db, actor, user_id)
    sums, month = _sums(db, actor.tenant_id), _sums(db, actor.tenant_id, _month_start(actor))
    entries = db.scalars(select(PayEntry).where(PayEntry.user_id == user.id)
                         .order_by(PayEntry.date.desc(), PayEntry.id.desc()).limit(100))
    return EmployeeDetailOut(**_employee(user, sums, month).model_dump(), entries=[
        EntryOut(id=e.id, kind=e.kind, amount=e.amount, date=e.date, comment=e.comment, method=e.method,
                 author_name=e.author.name, created_at=e.created_at) for e in entries])


def set_salary(db: Session, actor: User, user_id: int, data: SalaryIn) -> EmployeeDetailOut:
    user = _user(db, actor, user_id)
    user.salary_month = data.salary_month or None
    log_action(db, actor, "salary_set", {"name": user.name, "amount": user.salary_month})
    db.commit()
    return detail(db, actor, user.id)


def add_entry(db: Session, actor: User, user_id: int, data: EntryIn) -> EmployeeDetailOut:
    user = _user(db, actor, user_id)
    day = data.date or today_for(actor)
    check_date_allowed(actor, day)
    entry = PayEntry(tenant_id=actor.tenant_id, user_id=user.id, kind=data.kind, amount=data.amount, date=day,
                     comment=data.comment.strip(), author_id=actor.id)
    if data.kind in PAID_OUT:
        entry.method = data.method or "cash"
        word = "аванс" if data.kind == "advance" else "зарплата"
        t = TransactionRepository(db).add(Transaction(
            tenant_id=actor.tenant_id, type="expense", amount=data.amount,
            category_id=salary_category(db, actor.tenant_id).id, method=entry.method, date=day, author_id=actor.id,
            comment=f"{user.name} · {word}{' · ' + entry.comment if entry.comment else ''}"[:200]))
        entry.transaction_id = t.id
    db.add(entry)
    log_action(db, actor, "pay_entry", {"name": user.name, "kind": data.kind, "amount": data.amount,
                                        "method": entry.method}, change=False)
    db.commit()
    return detail(db, actor, user.id)


def delete_entry(db: Session, actor: User, entry_id: int) -> EmployeeDetailOut:
    entry = db.scalar(select(PayEntry).where(PayEntry.id == entry_id, PayEntry.tenant_id == actor.tenant_id))
    if not entry:
        raise AppError(404, "not_found")
    check_date_allowed(actor, entry.date)
    user_id, transaction_id = entry.user_id, entry.transaction_id
    user = db.get(User, user_id)
    log_action(db, actor, "pay_entry_delete", {"name": user.name, "kind": entry.kind, "amount": entry.amount})
    db.delete(entry)
    db.flush()
    if transaction_id:
        money = TransactionRepository(db)
        t = money.get(actor.tenant_id, transaction_id)
        if t:
            money.delete(t)
    db.commit()
    return detail(db, actor, user_id)
