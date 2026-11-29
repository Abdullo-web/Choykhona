"""Правила поставщиков: долг (закупки − оплаты), «долг с какого числа», оплата долга, история, цены."""
from collections import defaultdict

from sqlalchemy.orm import Session

from app.modules.journal.actions import log_action
from app.common.debts import debt_with_since
from app.common.errors import AppError
from app.core.business_dates import can_touch_day, check_date_allowed, today_for
from app.core.dependencies import has_permission
from app.modules.categories.models import CODE_PURCHASE
from app.modules.categories.repository import CategoryRepository
from app.modules.money.models import Transaction
from app.modules.money.repository import TransactionRepository
from app.modules.stock.models import StockMove
from app.modules.suppliers.models import Supplier, SupplierPayment
from app.modules.suppliers.repository import SupplierPaymentRepository, SupplierRepository
from app.modules.suppliers.schemas import (
    HistoryItem, PaymentCreate, PricePoint, ProductPrices, SupplierCreate, SupplierDetailOut, SupplierName,
    SupplierOut, SuppliersListOut, SupplierUpdate,
)
from app.modules.users.models import User

UNIT_RU = {"kg": "кг", "g": "г", "l": "л", "pcs": "шт", "pack": "пачка", "box": "коробка", "sack": "мешок"}
UNIT_TJ = {"kg": "кг", "g": "г", "l": "л", "pcs": "дона", "pack": "баста", "box": "қуттӣ", "sack": "халта"}


def debt_of(purchases: list[StockMove], paid_total: int):
    """Долг поставщику и «с какого числа» (неоплаченная часть каждой закупки = total − paid_amount)."""
    return debt_with_since([(m.date, m.total - m.paid_amount) for m in purchases], paid_total)


def _out(s: Supplier, purchases: list[StockMove], paid_total: int, last_purchase) -> SupplierOut:
    debt, since = debt_of(purchases, paid_total)
    return SupplierOut(id=s.id, name=s.name, phone=s.phone, comment=s.comment, is_active=s.is_active,
                       debt=debt, debt_since=since, last_purchase=last_purchase)


def _get(db: Session, actor: User, supplier_id: int) -> Supplier:
    supplier = SupplierRepository(db).get(actor.tenant_id, supplier_id)
    if not supplier:
        raise AppError(404, "not_found")
    return supplier


def list_suppliers(db: Session, actor: User, include_hidden: bool) -> SuppliersListOut:
    repo = SupplierRepository(db)
    by_supplier = defaultdict(list)
    for m in repo.purchases(actor.tenant_id):
        by_supplier[m.supplier_id].append(m)
    paid = SupplierPaymentRepository(db).totals(actor.tenant_id)
    last = repo.last_purchase_dates(actor.tenant_id)
    suppliers = [_out(s, by_supplier[s.id], paid.get(s.id, 0), last.get(s.id))
                 for s in repo.list(actor.tenant_id, include_hidden)]
    suppliers.sort(key=lambda s: (-max(s.debt, 0), s.name.lower()))  # сначала те, кому должны больше
    return SuppliersListOut(suppliers=suppliers, total_debt=sum(max(s.debt, 0) for s in suppliers))


def names(db: Session, actor: User) -> list[SupplierName]:
    return [SupplierName(id=s.id, name=s.name) for s in SupplierRepository(db).list(actor.tenant_id, False)]


def create_supplier(db: Session, actor: User, data: SupplierCreate) -> SupplierOut:
    supplier = SupplierRepository(db).add(Supplier(tenant_id=actor.tenant_id, name=data.name,
                                                   phone=data.phone.strip(), comment=data.comment.strip()))
    log_action(db, actor, "supplier_create", {"name": supplier.name})
    db.commit()
    return _out(supplier, [], 0, None)


def update_supplier(db: Session, actor: User, supplier_id: int, data: SupplierUpdate) -> SupplierOut:
    supplier = _get(db, actor, supplier_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(supplier, field, value.strip() if isinstance(value, str) else value)
    log_action(db, actor, "supplier_update", {"name": supplier.name, "hidden": not supplier.is_active})
    db.commit()
    return _supplier_out(db, actor, supplier)


def _supplier_out(db: Session, actor: User, supplier: Supplier) -> SupplierOut:
    purchases = SupplierRepository(db).purchases(actor.tenant_id, supplier.id)
    paid = sum(p.amount for p in SupplierPaymentRepository(db).for_supplier(supplier.id))
    return _out(supplier, purchases, paid, purchases[-1].date if purchases else None)


def detail(db: Session, actor: User, supplier_id: int) -> SupplierDetailOut:
    supplier = _get(db, actor, supplier_id)
    purchases = SupplierRepository(db).purchases(actor.tenant_id, supplier.id)
    payments = SupplierPaymentRepository(db).for_supplier(supplier.id)
    can_delete_money = has_permission(actor, "money.delete")

    history = [
        HistoryItem(
            kind="purchase", id=m.id, date=m.date, created_at=m.created_at,
            title=f"{m.product.name_ru} {_qty(m)} {UNIT_RU[m.product.unit]}",
            title_tj=f"{m.product.name_tj} {_qty(m)} {UNIT_TJ[m.product.unit]}",
            amount=m.total, paid_now=m.paid_amount, method=None, author_name=m.author.name, can_delete=False,
        )
        for m in purchases
    ] + [
        HistoryItem(
            kind="payment", id=p.id, date=p.date, created_at=p.created_at, title=p.comment, title_tj=p.comment,
            amount=p.amount, paid_now=None, method=p.method, author_name=p.author.name,
            can_delete=can_delete_money and can_touch_day(actor, p.date),
        )
        for p in payments
    ]
    history.sort(key=lambda h: (h.date, h.created_at), reverse=True)

    prices: dict[int, ProductPrices] = {}
    for m in reversed(purchases):  # от новых к старым
        entry = prices.setdefault(m.product_id, ProductPrices(
            product_id=m.product_id, name_ru=m.product.name_ru, name_tj=m.product.name_tj, unit=m.product.unit, points=[],
        ))
        entry.points.append(PricePoint(date=m.date, unit_price=m.unit_price))

    paid_total = sum(p.amount for p in payments)
    return SupplierDetailOut(
        supplier=_out(supplier, purchases, paid_total, purchases[-1].date if purchases else None),
        history=history,
        prices=sorted(prices.values(), key=lambda p: p.name_ru),
    )


def _qty(m: StockMove) -> str:
    return format(m.qty.normalize(), "f").replace(".", ",")


def pay_debt(db: Session, actor: User, supplier_id: int, data: PaymentCreate) -> SupplierOut:
    """Оплата долга: уходит в расходы «Закупка продуктов». Больше долга заплатить нельзя (защита от опечатки)."""
    supplier = _get(db, actor, supplier_id)
    current = _supplier_out(db, actor, supplier)
    if data.amount > current.debt:
        raise AppError(422, "payment_exceeds_debt", debt=max(current.debt, 0))
    day = data.date or today_for(actor)
    check_date_allowed(actor, day)
    category = CategoryRepository(db).get_by_code(actor.tenant_id, CODE_PURCHASE)
    note = f"Оплата долга: {supplier.name}" + (f" · {data.comment.strip()}" if data.comment.strip() else "")
    transaction = TransactionRepository(db).add(Transaction(
        tenant_id=actor.tenant_id, type="expense", amount=data.amount, category_id=category.id,
        method=data.method, date=day, author_id=actor.id, comment=note,
    ))
    SupplierPaymentRepository(db).add(SupplierPayment(
        tenant_id=actor.tenant_id, supplier_id=supplier.id, amount=data.amount, method=data.method, date=day,
        comment=note, author_id=actor.id, transaction_id=transaction.id,
    ))
    log_action(db, actor, "supplier_payment", {"name": supplier.name, "amount": data.amount, "method": data.method})
    db.commit()
    return _supplier_out(db, actor, supplier)


def delete_payment(db: Session, actor: User, payment_id: int) -> None:
    """Удаление оплаты: расход в «Деньгах» удаляется вместе с ней, долг снова растёт."""
    payments = SupplierPaymentRepository(db)
    payment = payments.get(actor.tenant_id, payment_id)
    if not payment:
        raise AppError(404, "not_found")
    if not can_touch_day(actor, payment.date):
        raise AppError(403, "backdate_forbidden")
    transaction_id = payment.transaction_id
    log_action(db, actor, "supplier_payment_delete", {
        "name": SupplierRepository(db).get(actor.tenant_id, payment.supplier_id).name, "amount": payment.amount,
        "author": payment.author.name,
    })
    payments.delete(payment)
    db.flush()
    money = TransactionRepository(db)
    money.delete(money.get(actor.tenant_id, transaction_id))
    db.commit()
