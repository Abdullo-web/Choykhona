"""Казан: повар записал, сколько продуктов реально взял и сколько порций примерно выйдет.
Продукты списываются со склада сразу (движения типа «cook»), а продажи этого блюда их уже не списывают."""
from datetime import date

from decimal import Decimal

from sqlalchemy import BigInteger, Date, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, CreatedAtMixin
from app.modules.menu.models import Dish
from app.modules.stock.models import Product
from app.modules.users.models import User


class KazanBatch(CreatedAtMixin, Base):
    __tablename__ = "kazan_batches"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    dish_id: Mapped[int] = mapped_column(ForeignKey("dishes.id"), index=True)
    date: Mapped[date] = mapped_column(Date)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    portions: Mapped[int] = mapped_column()  # сколько порций примерно выйдет
    cost: Mapped[int] = mapped_column(BigInteger, default=0)  # продукты по последним ценам закупки, дирамы
    comment: Mapped[str] = mapped_column(String(200), default="")

    dish: Mapped[Dish] = relationship(lazy="joined")
    author: Mapped[User] = relationship(lazy="joined")
    items: Mapped[list["KazanItem"]] = relationship(
        lazy="selectin", cascade="all, delete-orphan", order_by="KazanItem.id")


class KazanItem(Base):
    """Что повар положил в казан (как записал). Со склада списано столько же или меньше, если не хватило."""
    __tablename__ = "kazan_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    kazan_id: Mapped[int] = mapped_column(ForeignKey("kazan_batches.id", ondelete="CASCADE"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    qty: Mapped[Decimal] = mapped_column(Numeric(14, 3))

    product: Mapped[Product] = relationship(lazy="joined")
