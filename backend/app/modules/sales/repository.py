"""Работа с таблицами продаж. Всё — внутри своей чайханы."""
from __future__ import annotations

from datetime import date

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.modules.sales.models import CREDIT, Sale, SaleLine
from app.modules.stock.models import SALE, StockMove


class SaleRepository:
    def __init__(self, db: Session):
        self.db = db

    def list(self, tenant_id: int, date_from: date, date_to: date, author_id: int | None = None) -> list[Sale]:
        query = select(Sale).where(Sale.tenant_id == tenant_id, Sale.date >= date_from, Sale.date <= date_to)
        if author_id is not None:
            query = query.where(Sale.author_id == author_id)
        return list(self.db.scalars(query.order_by(Sale.created_at.desc(), Sale.id.desc())))

    def get(self, tenant_id: int, sale_id: int) -> Sale | None:
        return self.db.scalar(select(Sale).where(Sale.id == sale_id, Sale.tenant_id == tenant_id))

    def credit_sales(self, tenant_id: int, guest_id: int | None = None) -> list[Sale]:
        """Продажи в долг от старых к новым (для «должен с какого числа»)."""
        query = select(Sale).where(Sale.tenant_id == tenant_id, Sale.kind == CREDIT)
        if guest_id is not None:
            query = query.where(Sale.guest_id == guest_id)
        return list(self.db.scalars(query.order_by(Sale.date, Sale.id)))

    def count_by_day(self, tenant_id: int, date_from: date, date_to: date) -> dict[date, int]:
        query = (
            select(Sale.date, func.count())
            .where(Sale.tenant_id == tenant_id, Sale.date >= date_from, Sale.date <= date_to)
            .group_by(Sale.date)
        )
        return {row[0]: int(row[1]) for row in self.db.execute(query)}

    def dish_was_sold(self, dish_id: int) -> bool:
        return self.db.scalar(select(exists().where(SaleLine.dish_id == dish_id)))

    def moves(self, sale_id: int) -> list[StockMove]:
        """Что списалось со склада по этой продаже."""
        query = select(StockMove).where(StockMove.sale_id == sale_id, StockMove.type == SALE)
        return list(self.db.scalars(query.order_by(StockMove.id)))

    def linked_transaction_ids(self, transaction_ids: list[int]) -> set[int]:
        if not transaction_ids:
            return set()
        query = select(Sale.transaction_id).where(Sale.transaction_id.in_(transaction_ids))
        return set(self.db.scalars(query))

    def add(self, sale: Sale) -> Sale:
        self.db.add(sale)
        self.db.flush()
        return sale

    def delete(self, sale: Sale) -> None:
        self.db.delete(sale)
