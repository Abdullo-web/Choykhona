"""Гости, которые берут в долг, и их оплаты. Долг гостя = продажи в долг − оплаты."""
from datetime import date

from sqlalchemy import BigInteger, Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, CreatedAtMixin
from app.modules.users.models import User


class Guest(CreatedAtMixin, Base):
    __tablename__ = "guests"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    phone: Mapped[str] = mapped_column(String(30), default="")
    is_active: Mapped[bool] = mapped_column(default=True)


class GuestPayment(CreatedAtMixin, Base):
    """Гость отдал долг. Вместе с этим пишется доход «Выручка зала»."""

    __tablename__ = "guest_payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"))
    guest_id: Mapped[int] = mapped_column(ForeignKey("guests.id"), index=True)
    amount: Mapped[int] = mapped_column(BigInteger)
    method: Mapped[str] = mapped_column(String(10))
    date: Mapped[date] = mapped_column(Date)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    transaction_id: Mapped[int] = mapped_column(ForeignKey("transactions.id"), index=True)

    author: Mapped[User] = relationship(lazy="joined")
