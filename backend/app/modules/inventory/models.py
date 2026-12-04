"""Инвентаризация (пересчёт склада): что было по программе, сколько насчитали на полке.
Разница сама становится движением склада: меньше — списание, больше — приход без цены (не закупка)."""
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, CreatedAtMixin
from app.modules.stock.models import QTY, Product
from app.modules.users.models import User


class Inventory(CreatedAtMixin, Base):
    __tablename__ = "inventories"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    date: Mapped[date] = mapped_column(Date)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    comment: Mapped[str] = mapped_column(String(200), default="")

    author: Mapped[User] = relationship(lazy="joined")
    lines: Mapped[list["InventoryLine"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="InventoryLine.id")


class InventoryLine(Base):
    __tablename__ = "inventory_lines"

    id: Mapped[int] = mapped_column(primary_key=True)
    inventory_id: Mapped[int] = mapped_column(ForeignKey("inventories.id", ondelete="CASCADE"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    expected: Mapped[Decimal] = mapped_column(QTY)  # было по программе
    counted: Mapped[Decimal] = mapped_column(QTY)  # насчитали
    price: Mapped[int | None] = mapped_column()  # последняя цена закупки на тот момент (для суммы недостачи)
    move_id: Mapped[int | None] = mapped_column(ForeignKey("stock_moves.id", ondelete="SET NULL", name="fk_inventory_lines_move"))

    product: Mapped[Product] = relationship(lazy="joined")
