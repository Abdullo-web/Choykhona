"""Поставщики и оплаты их долгов. Долг = все закупки у поставщика − все оплаты."""
from datetime import date

from sqlalchemy import BigInteger, Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, CreatedAtMixin
from app.modules.users.models import User


class Supplier(CreatedAtMixin, Base):
    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    name: Mapped[str] = mapped_column(String(80))  # например «мясник Ҷамшед»
    phone: Mapped[str] = mapped_column(String(30), default="")
    comment: Mapped[str] = mapped_column(String(200), default="")
    is_active: Mapped[bool] = mapped_column(default=True)  # false — скрыт


class SupplierPayment(CreatedAtMixin, Base):
    """Оплата долга поставщику. Вместе с ней пишется расход «Закупка продуктов»."""

    __tablename__ = "supplier_payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"))
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"), index=True)
    amount: Mapped[int] = mapped_column(BigInteger)  # дирамы
    method: Mapped[str] = mapped_column(String(10))
    date: Mapped[date] = mapped_column(Date)
    comment: Mapped[str] = mapped_column(String(200), default="")
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    transaction_id: Mapped[int] = mapped_column(ForeignKey("transactions.id"), index=True)

    author: Mapped[User] = relationship(lazy="joined")
