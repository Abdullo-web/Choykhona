"""Правила денег: кто что видит, запись «задним числом», удаление, итоги и балансы."""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.journal.actions import log_action
from app.common.errors import AppError
from app.core.business_dates import can_touch_day, check_date_allowed, today_for
from app.core.dependencies import has_permission
from app.modules.categories.repository import CategoryRepository
from app.modules.money.models import METHODS, Transaction
from app.modules.money.repository import TransactionRepository
from app.modules.money.schemas import Balance, MoneyListOut, Totals, TransactionCreate, TransactionOut
from app.modules.guests.repository import GuestPaymentRepository
from app.modules.sales.repository import SaleRepository
from app.modules.stock.repository import StockMoveRepository
from app.modules.suppliers.repository import SupplierPaymentRepository
from app.modules.users.models import User


def sees_all(user: User) -> bool:
    return has_permission(user, "money.view_all")


def _can_delete(actor: User, t: Transaction, source: str) -> bool:
    if source != "manual" or not has_permission(actor, "money.delete"):
        return False
    if not can_touch_day(actor, t.date):
        return False
    return sees_all(actor) or t.author_id == actor.id


def _to_out(actor: User, t: Transaction, source: str = "manual") -> TransactionOut:
    return TransactionOut(
        id=t.id, type=t.type, amount=t.amount, category_id=t.category_id,
        category_ru=t.category.name_ru, category_tj=t.category.name_tj, method=t.method, date=t.date,
        created_at=t.created_at, author_id=t.author_id, author_name=t.author.name, comment=t.comment,
        source=source, can_delete=_can_delete(actor, t, source),
    )


def _sources(db: Session, ids: list[int]) -> dict[int, str]:
    """Откуда взялись денежные записи: приход товара или оплата поставщику."""
    sources = {i: "stock" for i in StockMoveRepository(db).linked_transaction_ids(ids)}
    sources.update({i: "supplier" for i in SupplierPaymentRepository(db).linked_transaction_ids(ids)})
    sources.update({i: "sale" for i in SaleRepository(db).linked_transaction_ids(ids)})
    sources.update({i: "guest" for i in GuestPaymentRepository(db).linked_transaction_ids(ids)})
    if ids:  # зарплата и разница кассы при закрытии смены
        from app.modules.payroll.models import PayEntry
        from app.modules.shifts.models import ShiftClose

        sources.update({i: "payroll" for i in db.scalars(select(PayEntry.transaction_id).where(PayEntry.transaction_id.in_(ids)))})
        sources.update({i: "shift" for i in db.scalars(select(ShiftClose.transaction_id).where(ShiftClose.transaction_id.in_(ids)))})
    return sources


def list_money(db: Session, actor: User, date_from: date, date_to: date, type_: str | None) -> MoneyListOut:
    if date_from > date_to:
        raise AppError(422, "validation_error")
    repo = TransactionRepository(db)
    today = today_for(actor)
    # Без права «Видеть все» — только свои записи.
    author_id = None if sees_all(actor) else actor.id
    rows = repo.list(actor.tenant_id, date_from, date_to, author_id, type_)
    sources = _sources(db, [t.id for t in rows])
    items = [_to_out(actor, t, sources.get(t.id, "manual")) for t in rows]
    totals = None
    if sees_all(actor) or has_permission(actor, "reports"):
        raw = repo.totals(actor.tenant_id, date_from, date_to)
        income, income_count = raw.get("income", (0, 0))
        expense, expense_count = raw.get("expense", (0, 0))
        totals = Totals(income=income, expense=expense, income_count=income_count, expense_count=expense_count)
    return MoneyListOut(items=items, totals=totals, today=today)


def create_transaction(db: Session, actor: User, data: TransactionCreate) -> TransactionOut:
    category = CategoryRepository(db).get(actor.tenant_id, data.category_id)
    if not category or category.is_hidden or category.type != data.type:
        raise AppError(422, "category_invalid")
    day = data.date or today_for(actor)
    check_date_allowed(actor, day)
    t = TransactionRepository(db).add(
        Transaction(tenant_id=actor.tenant_id, type=data.type, amount=data.amount, category_id=category.id,
                    method=data.method, date=day, author_id=actor.id, comment=data.comment.strip())
    )
    log_action(db, actor, "money_create", {
        "type": data.type, "amount": data.amount, "category_ru": category.name_ru, "category_tj": category.name_tj,
        "method": data.method, "date": day.isoformat(), "comment": data.comment.strip(),
    })
    db.commit()
    db.refresh(t)
    return _to_out(actor, t)


def delete_transaction(db: Session, actor: User, transaction_id: int) -> None:
    repo = TransactionRepository(db)
    t = repo.get(actor.tenant_id, transaction_id)
    if not t or not (sees_all(actor) or t.author_id == actor.id):
        raise AppError(404, "not_found")
    if not can_touch_day(actor, t.date):
        raise AppError(403, "backdate_forbidden")
    source = _sources(db, [t.id]).get(t.id)
    if source:  # удаляется только там, где создана: приход на складе или оплата у поставщика
        raise AppError(409, f"linked_to_{source}")
    log_action(db, actor, "money_delete", {
        "type": t.type, "amount": t.amount, "category_ru": t.category.name_ru, "category_tj": t.category.name_tj,
        "method": t.method, "date": t.date.isoformat(), "author": t.author.name,
    })
    repo.delete(t)
    db.commit()


def recent_records(db: Session, actor: User, limit: int = 8) -> list[TransactionOut]:
    """Для Главной: «Последние операции» (видит все) или «Мои записи за сегодня»."""
    repo = TransactionRepository(db)
    if sees_all(actor):
        rows = repo.recent(actor.tenant_id, limit)
    else:
        rows = repo.recent(actor.tenant_id, 50, author_id=actor.id, day=today_for(actor))
    sources = _sources(db, [t.id for t in rows])
    return [_to_out(actor, t, sources.get(t.id, "manual")) for t in rows]


def balances(db: Session, actor: User) -> list[Balance]:
    """Балансы: карты — все доходы этим способом − все расходы; наличные — в кассе за открытую смену."""
    raw = TransactionRepository(db).balances(actor.tenant_id)
    # Наличные — только пока открыта смена: сколько кассир написал утром + наличные за смену.
    # Смены нет — не показываем: «все наличные за всё время» в кассе не лежат.
    from app.modules.shifts.service import cash_in_register  # здесь — чтобы не было круговой зависимости

    in_register = cash_in_register(db, actor.tenant_id)
    out = []
    for m in METHODS:
        if m == "cash":
            if in_register is not None:
                out.append(Balance(method=m, amount=in_register))
        elif m != "other" or raw.get(m):
            out.append(Balance(method=m, amount=raw.get(m, 0)))
    return out
