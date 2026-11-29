"""Запросы для отчётов — только чтение, по данным своей чайханы за период."""
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.categories.models import Category
from app.modules.money.models import Transaction
from app.modules.sales.models import Sale, SaleLine
from app.modules.stock.models import Product, StockMove
from app.modules.users.models import User


class ReportRepository:
    def __init__(self, db: Session, tenant_id: int, date_from: date, date_to: date):
        self.db = db
        self.tenant_id = tenant_id
        self.date_from = date_from
        self.date_to = date_to

    def _money(self, *columns):
        return (
            select(*columns)
            .where(Transaction.tenant_id == self.tenant_id,
                   Transaction.date >= self.date_from, Transaction.date <= self.date_to)
        )

    def money_by_day(self):
        """(день, тип, сумма)"""
        q = self._money(Transaction.date, Transaction.type, func.sum(Transaction.amount), func.count())
        return list(self.db.execute(q.group_by(Transaction.date, Transaction.type)))

    def income_by_method(self):
        q = self._money(Transaction.method, func.sum(Transaction.amount)).where(Transaction.type == "income")
        return list(self.db.execute(q.group_by(Transaction.method)))

    def by_category(self):
        """(тип, id категории, RU, TJ, сумма)"""
        q = self._money(Transaction.type, Category.id, Category.name_ru, Category.name_tj, func.sum(Transaction.amount))
        q = q.join(Category, Category.id == Transaction.category_id)
        return list(self.db.execute(q.group_by(Transaction.type, Category.id, Category.name_ru, Category.name_tj)))

    def by_author(self):
        """(имя, тип, сумма)"""
        q = self._money(User.name, Transaction.type, func.sum(Transaction.amount)).join(User, User.id == Transaction.author_id)
        return list(self.db.execute(q.group_by(User.id, User.name, Transaction.type)))

    def sales(self) -> list[Sale]:
        q = select(Sale).where(Sale.tenant_id == self.tenant_id, Sale.date >= self.date_from, Sale.date <= self.date_to)
        return list(self.db.scalars(q))

    def sale_lines(self):
        """(вид продажи, строка) — для прибыли по блюдам."""
        q = (
            select(Sale.kind, SaleLine)
            .join(SaleLine, SaleLine.sale_id == Sale.id)
            .where(Sale.tenant_id == self.tenant_id, Sale.date >= self.date_from, Sale.date <= self.date_to)
        )
        return list(self.db.execute(q))

    def stock_by_product(self):
        """(товар, тип движения, количество)"""
        q = (
            select(Product, StockMove.type, func.sum(StockMove.qty))
            .join(Product, Product.id == StockMove.product_id)
            .where(StockMove.tenant_id == self.tenant_id,
                   StockMove.date >= self.date_from, StockMove.date <= self.date_to)
            .group_by(Product.id, StockMove.type)
        )
        return list(self.db.execute(q))
