"""Экран кухни: заказ для повара (тикет). Создаётся сам, когда кассир продаёт, официант добавляет блюда
на стол или подтверждает заказ гостя по QR. В тикет попадают только блюда с галочкой «Готовит кухня»."""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, CreatedAtMixin

NEW, COOKING, READY, CANCELLED = "new", "cooking", "ready", "cancelled"
SOURCES = ("cashier", "waiter", "qr", "staff")  # касса, официант, гость по QR, обед персонала


class KitchenTicket(CreatedAtMixin, Base):
    __tablename__ = "kitchen_tickets"
    __table_args__ = (Index("ix_kitchen_tenant_created", "tenant_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"))
    number: Mapped[int] = mapped_column()  # номер за день: 1, 2, 3…
    label: Mapped[str] = mapped_column(String(60))  # «Стол 3», «Касса», «Персонал»
    source: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(10), default=NEW)
    note: Mapped[str] = mapped_column(String(200), default="")
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    table_order_id: Mapped[int | None] = mapped_column(ForeignKey("table_orders.id", ondelete="SET NULL"), index=True)
    # Удалили продажу (ошибка кассира) — тикет исчезает вместе с ней
    sale_id: Mapped[int | None] = mapped_column(ForeignKey("sales.id", ondelete="CASCADE"), index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ready_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    items: Mapped[list["KitchenItem"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="KitchenItem.id")


class KitchenItem(Base):
    __tablename__ = "kitchen_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("kitchen_tickets.id", ondelete="CASCADE"), index=True)
    name_ru: Mapped[str] = mapped_column(String(80))
    name_tj: Mapped[str] = mapped_column(String(80))
    half: Mapped[bool] = mapped_column(default=False)
    qty: Mapped[int] = mapped_column()
    note: Mapped[str] = mapped_column(String(120), default="")
