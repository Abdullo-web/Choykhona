"""Таблица денег: каждая запись — доход или расход. Суммы в дирамах (1 сом. = 100 дирам)."""
from datetime import date

from sqlalchemy import BigInteger, Date, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, CreatedAtMixin
from app.modules.categories.models import Category
from app.modules.users.models import User

# Способы оплаты
METHODS = ("cash", "alif", "dc", "km", "other")  # Наличные, Алиф, Душанбе Сити, Корти Милли, Другое


class Transaction(CreatedAtMixin, Base):
    __tablename__ = "transactions"
    __table_args__ = (Index("ix_transactions_tenant_date", "tenant_id", "date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"))
    type: Mapped[str] = mapped_column(String(10))  # income | expense
    amount: Mapped[int] = mapped_column(BigInteger)  # в дирамах, всегда > 0
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    method: Mapped[str] = mapped_column(String(10))
    date: Mapped[date] = mapped_column(Date)  # день операции (по времени чайханы)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    comment: Mapped[str] = mapped_column(String(200), default="")

    category: Mapped[Category] = relationship(lazy="joined")
    author: Mapped[User] = relationship(lazy="joined")
