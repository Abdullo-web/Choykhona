"""Смена кассира: утром «Открыть смену» — сколько денег в кассе; вечером «Закрыть смену» — пересчитали.
Программа считает только эту смену: было в начале + пришло наличными − ушло = должно быть."""
from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, CreatedAtMixin
from app.modules.users.models import User

OPEN, CLOSED = "open", "closed"


class ShiftClose(CreatedAtMixin, Base):
    """Одна смена. created_at — когда открыли (у старых записей — когда закрыли)."""

    __tablename__ = "shift_closes"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    status: Mapped[str] = mapped_column(String(10), default=CLOSED, server_default=CLOSED)
    date: Mapped[date] = mapped_column(Date)  # день открытия
    opened_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    opening: Mapped[int | None] = mapped_column(BigInteger)  # было в кассе в начале — пишет кассир
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))  # кто закрыл
    expected: Mapped[int | None] = mapped_column(BigInteger)  # должно быть при закрытии
    counted: Mapped[int | None] = mapped_column(BigInteger)  # насчитали
    taken: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")  # не используется (было «забрали»)
    left: Mapped[int | None] = mapped_column(BigInteger)  # не используется
    comment: Mapped[str] = mapped_column(String(200), default="")
    # Разницу записали в «Деньги» (недостача — расход, излишек — доход)
    transaction_id: Mapped[int | None] = mapped_column(ForeignKey("transactions.id", ondelete="SET NULL", name="fk_shift_closes_transaction"))

    author: Mapped[User | None] = relationship(lazy="joined", foreign_keys=[author_id])
    opener: Mapped[User | None] = relationship(lazy="joined", foreign_keys=[opened_by])
