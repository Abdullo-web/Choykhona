"""Столы и топчаны и их открытые счета. Официант открывает стол и добавляет блюда весь вечер;
гость может заказать сам по QR на столе (такие блюда ждут подтверждения официанта).
«Закрыть счёт» = обычная продажа (склад, деньги, карта гостя) — счёт хранит ссылку на неё."""
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, CreatedAtMixin
from app.modules.users.models import User

KINDS = ("table", "topchan", "room")  # стол, топчан, кабинка
OPEN, CLOSED, CANCELLED = "open", "closed", "cancelled"
STAFF_ITEM, GUEST_ITEM = "staff", "guest"
PENDING, ACCEPTED = "pending", "accepted"  # блюда гостя ждут подтверждения официанта


class DiningTable(CreatedAtMixin, Base):
    __tablename__ = "dining_tables"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    name: Mapped[str] = mapped_column(String(40))
    kind: Mapped[str] = mapped_column(String(10), default="table")
    seats: Mapped[int | None] = mapped_column()
    qr_token: Mapped[str] = mapped_column(String(40), unique=True)  # QR на столе: меню и заказ для гостя
    sort: Mapped[int] = mapped_column(default=0)
    is_active: Mapped[bool] = mapped_column(default=True)
    # Удалён: не виден нигде (и среди скрытых), QR не работает. Запись остаётся ради истории заказов.
    is_deleted: Mapped[bool] = mapped_column(default=False, server_default="false")


class TableOrder(CreatedAtMixin, Base):
    """Счёт стола. Открыт, пока гости сидят."""

    __tablename__ = "table_orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    table_id: Mapped[int] = mapped_column(ForeignKey("dining_tables.id"), index=True)
    status: Mapped[str] = mapped_column(String(10), default=OPEN)
    guests_count: Mapped[int | None] = mapped_column()
    opened_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))  # пусто — открыл гость по QR
    closed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sale_id: Mapped[int | None] = mapped_column(ForeignKey("sales.id", ondelete="SET NULL", name="fk_table_orders_sale"))

    table: Mapped[DiningTable] = relationship(lazy="joined")
    items: Mapped[list["TableOrderItem"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="TableOrderItem.id")
    opener: Mapped[User | None] = relationship(lazy="joined", foreign_keys=[opened_by])


class TableOrderItem(CreatedAtMixin, Base):
    __tablename__ = "table_order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("table_orders.id", ondelete="CASCADE"), index=True)
    dish_id: Mapped[int] = mapped_column(ForeignKey("dishes.id"))
    name_ru: Mapped[str] = mapped_column(String(80))
    name_tj: Mapped[str] = mapped_column(String(80))
    half: Mapped[bool] = mapped_column(default=False)
    qty: Mapped[int] = mapped_column()
    unit_price: Mapped[int] = mapped_column(BigInteger)  # цена на момент заказа (для показа; при закрытии — из меню)
    source: Mapped[str] = mapped_column(String(10), default=STAFF_ITEM)
    status: Mapped[str] = mapped_column(String(10), default=ACCEPTED)
    note: Mapped[str] = mapped_column(String(120), default="")
    added_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
