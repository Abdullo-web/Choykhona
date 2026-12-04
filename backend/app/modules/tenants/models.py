"""Таблица чайхан. Каждая чайхана-подписчик видит только свои данные (у всех записей есть tenant_id)."""
from datetime import date

from datetime import datetime

from sqlalchemy import Date, DateTime, String
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.config import settings
from app.database import Base, CreatedAtMixin


class Tenant(CreatedAtMixin, Base):
    __tablename__ = "tenants"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    timezone: Mapped[str] = mapped_column(String(64), default=settings.default_timezone)
    is_active: Mapped[bool] = mapped_column(default=True)  # false — чайхана отключена вручную
    # Подписка оплачена до этого дня включительно. Пусто — без срока (например, своя чайхана).
    paid_until: Mapped[date | None] = mapped_column(Date)
    # PIN владельца для опасных действий (удаления, отмены). Пусто — PIN не спрашиваем
    owner_pin_hash: Mapped[str | None] = mapped_column(String(255))
    # Сведения для хозяина программы (админка): где находится и как связаться
    city: Mapped[str] = mapped_column(String(60), default="", server_default="")
    address: Mapped[str] = mapped_column(String(200), default="", server_default="")
    phone: Mapped[str] = mapped_column(String(30), default="", server_default="")
    whatsapp: Mapped[str] = mapped_column(String(30), default="", server_default="")
    note: Mapped[str] = mapped_column(String(300), default="", server_default="")  # заметка хозяина программы
    source: Mapped[str] = mapped_column(String(10), default="admin", server_default="admin")  # admin | signup (сам с сайта)
    # Проверка новой чайханы: draft (ещё не отправили) → pending (ждёт) → approved / rejected.
    # Пока не approved — в программе только экран «Подтверждение» и чат с администратором.
    verify_status: Mapped[str] = mapped_column(String(10), default="approved", server_default="approved")
    verify_note: Mapped[str] = mapped_column(String(300), default="", server_default="")  # причина отказа / комментарий чайханы
    verify_comment: Mapped[str] = mapped_column(String(300), default="", server_default="")
    verify_photos: Mapped[list[str]] = mapped_column(ARRAY(String(200)), default=list, server_default="{}")
    verify_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
