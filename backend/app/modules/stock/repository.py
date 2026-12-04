"""Работа с таблицами склада. Всё — внутри своей чайханы."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import case, exists, func, select
from sqlalchemy.orm import Session

from app.modules.stock.models import COOK, IN, SALE, Product, StockMove


def _signed_qty():
    return case((StockMove.type == IN, StockMove.qty), else_=-StockMove.qty)


class ProductRepository:
    def __init__(self, db: Session):
        self.db = db

    def list(self, tenant_id: int, include_hidden: bool) -> list[Product]:
        query = select(Product).where(Product.tenant_id == tenant_id)
        if not include_hidden:
            query = query.where(Product.is_active.is_(True))
        return list(self.db.scalars(query.order_by(Product.name_ru)))

    def get(self, tenant_id: int, product_id: int, lock: bool = False) -> Product | None:
        query = select(Product).where(Product.id == product_id, Product.tenant_id == tenant_id)
        if lock:  # чтобы два человека одновременно не списали один и тот же остаток
            query = query.with_for_update()
        return self.db.scalar(query)

    def add(self, product: Product) -> Product:
        self.db.add(product)
        self.db.flush()
        return product

    def delete(self, product: Product) -> None:
        self.db.delete(product)


class StockMoveRepository:
    def __init__(self, db: Session):
        self.db = db

    def remaining_all(self, tenant_id: int) -> dict[int, Decimal]:
        """Остатки всех товаров: {product_id: количество}."""
        query = (
            select(StockMove.product_id, func.sum(_signed_qty()))
            .where(StockMove.tenant_id == tenant_id)
            .group_by(StockMove.product_id)
        )
        return {row[0]: row[1] for row in self.db.execute(query)}

    def remaining(self, product_id: int) -> Decimal:
        value = self.db.scalar(select(func.sum(_signed_qty())).where(StockMove.product_id == product_id))
        return value or Decimal(0)

    def has_moves(self, product_id: int) -> bool:
        return self.db.scalar(select(exists().where(StockMove.product_id == product_id)))

    def incoming(self, product_id: int) -> list[StockMove]:
        """Приходы товара от старых к новым (партии для сроков годности)."""
        query = select(StockMove).where(StockMove.product_id == product_id, StockMove.type == IN)
        return list(self.db.scalars(query.order_by(StockMove.date, StockMove.id)))

    def outgoing_total(self, product_id: int) -> Decimal:
        query = select(func.sum(StockMove.qty)).where(StockMove.product_id == product_id, StockMove.type != IN)
        return self.db.scalar(query) or Decimal(0)

    def latest_price(self, product_id: int) -> int | None:
        query = (
            select(StockMove.unit_price)
            .where(StockMove.product_id == product_id, StockMove.type == IN)
            .order_by(StockMove.date.desc(), StockMove.id.desc())
            .limit(1)
        )
        return self.db.scalar(query)

    def list(self, tenant_id: int, date_from: date, date_to: date, type_: str | None = None,
             product_id: int | None = None, limit: int = 1000) -> list[StockMove]:
        query = select(StockMove).where(
            StockMove.tenant_id == tenant_id, StockMove.date >= date_from, StockMove.date <= date_to
        )
        if type_:
            query = query.where(StockMove.type == type_)
        else:
            # продажи — отдельно по дням, казаны — одной строкой на казан
            query = query.where(StockMove.type.not_in((SALE, COOK)))
        if product_id:
            query = query.where(StockMove.product_id == product_id)
        return list(self.db.scalars(query.order_by(StockMove.date.desc(), StockMove.id.desc()).limit(limit)))

    def sales_by_day(self, tenant_id: int, date_from: date, date_to: date):
        """Списания по продажам за период: (день, товар, сколько, число продаж)."""
        query = (
            select(StockMove.date, StockMove.product_id, func.sum(StockMove.qty), func.count(func.distinct(StockMove.sale_id)))
            .where(StockMove.tenant_id == tenant_id, StockMove.type == SALE,
                   StockMove.date >= date_from, StockMove.date <= date_to)
            .group_by(StockMove.date, StockMove.product_id)
        )
        return list(self.db.execute(query))

    def history(self, product_id: int, limit: int = 50) -> list[StockMove]:
        query = select(StockMove).where(StockMove.product_id == product_id)
        return list(self.db.scalars(query.order_by(StockMove.date.desc(), StockMove.id.desc()).limit(limit)))

    def get(self, tenant_id: int, move_id: int) -> StockMove | None:
        return self.db.scalar(select(StockMove).where(StockMove.id == move_id, StockMove.tenant_id == tenant_id))

    def linked_transaction_ids(self, transaction_ids: list[int]) -> set[int]:
        """Какие из денежных записей созданы приходом товара."""
        if not transaction_ids:
            return set()
        query = select(StockMove.transaction_id).where(StockMove.transaction_id.in_(transaction_ids))
        return set(self.db.scalars(query))

    def add(self, move: StockMove) -> StockMove:
        self.db.add(move)
        self.db.flush()
        return move

    def delete(self, move: StockMove) -> None:
        self.db.delete(move)
