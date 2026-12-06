"""Продажи (чеки) и их строки. Названия и цены блюд копируются в строку — отчёты не меняются,
если блюдо потом переименуют или поменяют цену. Себестоимость тоже запоминается на момент продажи."""
from datetime import date

from sqlalchemy import BigInteger, Date, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, CreatedAtMixin
from app.modules.guests.models import Guest
from app.modules.users.models import User

PAID = "paid"  # оплатили сразу
CREDIT = "credit"  # в долг (в кассу не попадает, пока гость не заплатит)
STAFF = "staff"  # обед персонала: денег не берём, продукты списываются


class Sale(CreatedAtMixin, Base):
    __tablename__ = "sales"
    __table_args__ = (Index("ix_sales_tenant_date", "tenant_id", "date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"))
    date: Mapped[date] = mapped_column(Date)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(10))  # paid | credit | staff
    method: Mapped[str | None] = mapped_column(String(10))  # только у paid
    guest_id: Mapped[int | None] = mapped_column(ForeignKey("guests.id"), index=True)  # только у credit
    guests_count: Mapped[int | None] = mapped_column()
    comment: Mapped[str] = mapped_column(String(200), default="")
    total: Mapped[int] = mapped_column(BigInteger)  # сколько реально взяли = по меню − скидка (у обеда персонала — справочно)
    # Взяли меньше, чем по меню: гостю не хватило 2 сомони, постоянный клиент… Строки чека — по ценам меню.
    discount: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    discount_reason: Mapped[str] = mapped_column(String(80), default="", server_default="")
    cost: Mapped[int] = mapped_column(BigInteger)  # себестоимость на момент продажи
    transaction_id: Mapped[int | None] = mapped_column(ForeignKey("transactions.id"), index=True)  # выручка

    lines: Mapped[list["SaleLine"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="SaleLine.id")
    author: Mapped[User] = relationship(lazy="joined")
    guest: Mapped[Guest | None] = relationship(lazy="joined")


class SaleLine(Base):
    __tablename__ = "sale_lines"

    id: Mapped[int] = mapped_column(primary_key=True)
    sale_id: Mapped[int] = mapped_column(ForeignKey("sales.id", ondelete="CASCADE"), index=True)
    dish_id: Mapped[int] = mapped_column(ForeignKey("dishes.id"), index=True)
    name_ru: Mapped[str] = mapped_column(String(80))
    name_tj: Mapped[str] = mapped_column(String(80))
    half: Mapped[bool] = mapped_column(default=False)  # ½ порции
    qty: Mapped[int] = mapped_column()
    unit_price: Mapped[int] = mapped_column(BigInteger)
    line_total: Mapped[int] = mapped_column(BigInteger)
    cost: Mapped[int] = mapped_column(BigInteger)  # себестоимость строки на момент продажи
