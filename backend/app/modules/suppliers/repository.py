"""Работа с таблицами поставщиков и их оплат. Всё — внутри своей чайханы."""
from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.stock.models import IN, StockMove
from app.modules.suppliers.models import Supplier, SupplierPayment


class SupplierRepository:
    def __init__(self, db: Session):
        self.db = db

    def list(self, tenant_id: int, include_hidden: bool) -> list[Supplier]:
        query = select(Supplier).where(Supplier.tenant_id == tenant_id)
        if not include_hidden:
            query = query.where(Supplier.is_active.is_(True))
        return list(self.db.scalars(query.order_by(Supplier.name)))

    def get(self, tenant_id: int, supplier_id: int) -> Supplier | None:
        return self.db.scalar(select(Supplier).where(Supplier.id == supplier_id, Supplier.tenant_id == tenant_id))

    def add(self, supplier: Supplier) -> Supplier:
        self.db.add(supplier)
        self.db.flush()
        return supplier

    # ---- Закупки у поставщиков (приходы товара с поставщиком) ----

    def _purchases(self, tenant_id: int):
        return select(StockMove).where(
            StockMove.tenant_id == tenant_id, StockMove.type == IN, StockMove.supplier_id.isnot(None)
        )

    def purchases(self, tenant_id: int, supplier_id: int | None = None) -> list[StockMove]:
        """Закупки от старых к новым (для «долг с какого числа»)."""
        query = self._purchases(tenant_id)
        if supplier_id is not None:
            query = query.where(StockMove.supplier_id == supplier_id)
        return list(self.db.scalars(query.order_by(StockMove.date, StockMove.id)))

    def last_purchase_dates(self, tenant_id: int) -> dict[int, date]:
        query = (
            select(StockMove.supplier_id, func.max(StockMove.date))
            .where(StockMove.tenant_id == tenant_id, StockMove.type == IN, StockMove.supplier_id.isnot(None))
            .group_by(StockMove.supplier_id)
        )
        return {row[0]: row[1] for row in self.db.execute(query)}


class SupplierPaymentRepository:
    def __init__(self, db: Session):
        self.db = db

    def totals(self, tenant_id: int) -> dict[int, int]:
        """Сколько всего заплатили каждому поставщику (оплаты долга)."""
        query = (
            select(SupplierPayment.supplier_id, func.sum(SupplierPayment.amount))
            .where(SupplierPayment.tenant_id == tenant_id)
            .group_by(SupplierPayment.supplier_id)
        )
        return {row[0]: int(row[1]) for row in self.db.execute(query)}

    def for_supplier(self, supplier_id: int) -> list[SupplierPayment]:
        query = select(SupplierPayment).where(SupplierPayment.supplier_id == supplier_id)
        return list(self.db.scalars(query.order_by(SupplierPayment.date, SupplierPayment.id)))

    def get(self, tenant_id: int, payment_id: int) -> SupplierPayment | None:
        return self.db.scalar(
            select(SupplierPayment).where(SupplierPayment.id == payment_id, SupplierPayment.tenant_id == tenant_id)
        )

    def linked_transaction_ids(self, transaction_ids: list[int]) -> set[int]:
        """Какие из денежных записей созданы оплатой поставщику."""
        if not transaction_ids:
            return set()
        query = select(SupplierPayment.transaction_id).where(SupplierPayment.transaction_id.in_(transaction_ids))
        return set(self.db.scalars(query))

    def add(self, payment: SupplierPayment) -> SupplierPayment:
        self.db.add(payment)
        self.db.flush()
        return payment

    def delete(self, payment: SupplierPayment) -> None:
        self.db.delete(payment)
