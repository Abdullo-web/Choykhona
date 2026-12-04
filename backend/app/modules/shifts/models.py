"""Закрытие смены: кассир пересчитал наличные — программа сравнила с тем, что должно быть в кассе."""
from datetime import date

from sqlalchemy import BigInteger, Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, CreatedAtMixin
from app.modules.users.models import User


class ShiftClose(CreatedAtMixin, Base):
    __tablename__ = "shift_closes"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    date: Mapped[date] = mapped_column(Date)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expected: Mapped[int] = mapped_column(BigInteger)  # должно быть наличных (по записям), дирамы
    counted: Mapped[int] = mapped_column(BigInteger)  # насчитали
    comment: Mapped[str] = mapped_column(String(200), default="")
    # Разницу записали в «Деньги» (недостача — расход, излишек — доход), чтобы баланс кассы совпал
    transaction_id: Mapped[int | None] = mapped_column(ForeignKey("transactions.id", ondelete="SET NULL", name="fk_shift_closes_transaction"))

    author: Mapped[User] = relationship(lazy="joined")
