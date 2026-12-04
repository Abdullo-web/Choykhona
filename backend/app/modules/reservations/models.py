"""Бронь стола / топчана / зала: кто, сколько гостей, когда, на сколько, предоплата."""
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, CreatedAtMixin
from app.modules.tables.models import DiningTable
from app.modules.users.models import User

BOOKED, SEATED, CANCELLED, NO_SHOW = "booked", "seated", "cancelled", "no_show"
ACTIVE = (BOOKED, SEATED)


class Reservation(CreatedAtMixin, Base):
    __tablename__ = "reservations"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    table_id: Mapped[int | None] = mapped_column(ForeignKey("dining_tables.id"), index=True)  # пусто — стол ещё не выбран
    name: Mapped[str] = mapped_column(String(80))
    phone: Mapped[str] = mapped_column(String(30), default="")
    guests: Mapped[int | None] = mapped_column()
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    minutes: Mapped[int] = mapped_column(default=120)  # на сколько занимают
    prepay: Mapped[int] = mapped_column(BigInteger, default=0)  # предоплата, дирамы
    transaction_id: Mapped[int | None] = mapped_column(ForeignKey("transactions.id", ondelete="SET NULL"))
    comment: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(10), default=BOOKED)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))

    table: Mapped[DiningTable | None] = relationship(lazy="joined")
    author: Mapped[User] = relationship(lazy="joined")
