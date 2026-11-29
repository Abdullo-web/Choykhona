"""Работа с таблицей денег. Всё — внутри своей чайханы."""
from __future__ import annotations

from datetime import date

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.modules.money.models import Transaction


class TransactionRepository:
    def __init__(self, db: Session):
        self.db = db

    def _filtered(self, query, tenant_id: int, date_from: date, date_to: date, author_id: int | None):
        query = query.where(Transaction.tenant_id == tenant_id, Transaction.date >= date_from, Transaction.date <= date_to)
        if author_id is not None:
            query = query.where(Transaction.author_id == author_id)
        return query

    def list(self, tenant_id: int, date_from: date, date_to: date, author_id: int | None,
             type_: str | None, limit: int = 1000) -> list[Transaction]:
        query = self._filtered(select(Transaction), tenant_id, date_from, date_to, author_id)
        if type_:
            query = query.where(Transaction.type == type_)
        return list(self.db.scalars(query.order_by(Transaction.date.desc(), Transaction.id.desc()).limit(limit)))

    def recent(self, tenant_id: int, limit: int, author_id: int | None = None, day: date | None = None) -> list[Transaction]:
        """Последние записи (для Главной)."""
        query = select(Transaction).where(Transaction.tenant_id == tenant_id)
        if author_id is not None:
            query = query.where(Transaction.author_id == author_id)
        if day is not None:
            query = query.where(Transaction.date == day)
        return list(self.db.scalars(query.order_by(Transaction.date.desc(), Transaction.id.desc()).limit(limit)))

    def totals(self, tenant_id: int, date_from: date, date_to: date) -> dict[str, tuple[int, int]]:
        """{тип: (сумма, количество)} за период."""
        query = self._filtered(
            select(Transaction.type, func.coalesce(func.sum(Transaction.amount), 0), func.count()),
            tenant_id, date_from, date_to, None,
        ).group_by(Transaction.type)
        return {row[0]: (int(row[1]), int(row[2])) for row in self.db.execute(query)}

    def balances(self, tenant_id: int) -> dict[str, int]:
        """Баланс по способу оплаты за всё время: доходы − расходы."""
        signed = case((Transaction.type == "income", Transaction.amount), else_=-Transaction.amount)
        query = (
            select(Transaction.method, func.coalesce(func.sum(signed), 0))
            .where(Transaction.tenant_id == tenant_id)
            .group_by(Transaction.method)
        )
        return {row[0]: int(row[1]) for row in self.db.execute(query)}

    def get(self, tenant_id: int, transaction_id: int) -> Transaction | None:
        return self.db.scalar(
            select(Transaction).where(Transaction.id == transaction_id, Transaction.tenant_id == tenant_id)
        )

    def add(self, transaction: Transaction) -> Transaction:
        self.db.add(transaction)
        self.db.flush()
        return transaction

    def delete(self, transaction: Transaction) -> None:
        self.db.delete(transaction)
