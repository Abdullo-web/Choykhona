"""Зарплата и авансы. Долг перед сотрудником = начислено − (авансы + выдано).
Аванс и выдача зарплаты — это ещё и расход «Зарплата» в «Деньгах» (удаляется вместе с записью)."""
from datetime import date

from sqlalchemy import BigInteger, Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, CreatedAtMixin
from app.modules.users.models import User

ACCRUAL = "accrual"  # начислено (за месяц, за смены, премия)
ADVANCE = "advance"  # аванс (выдали заранее)
PAYMENT = "payment"  # выдали зарплату
PENALTY = "penalty"  # удержание (штраф, порча) — уменьшает долг перед сотрудником
KINDS = (ACCRUAL, ADVANCE, PAYMENT, PENALTY)
PAID_OUT = (ADVANCE, PAYMENT)  # то, что реально выдали деньгами


class PayEntry(CreatedAtMixin, Base):
    __tablename__ = "pay_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)  # сотрудник
    kind: Mapped[str] = mapped_column(String(10))
    amount: Mapped[int] = mapped_column(BigInteger)  # дирамы, всегда > 0
    date: Mapped[date] = mapped_column(Date)
    comment: Mapped[str] = mapped_column(String(200), default="")
    method: Mapped[str | None] = mapped_column(String(10))  # для аванса и выдачи
    transaction_id: Mapped[int | None] = mapped_column(ForeignKey("transactions.id", ondelete="SET NULL", name="fk_pay_entries_transaction"))
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))

    author: Mapped[User] = relationship(lazy="joined", foreign_keys=[author_id])
