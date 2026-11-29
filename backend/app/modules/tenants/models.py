"""Таблица чайхан. Каждая чайхана-подписчик видит только свои данные (у всех записей есть tenant_id)."""
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.config import settings
from app.database import Base, CreatedAtMixin


class Tenant(CreatedAtMixin, Base):
    __tablename__ = "tenants"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    timezone: Mapped[str] = mapped_column(String(64), default=settings.default_timezone)
    is_active: Mapped[bool] = mapped_column(default=True)  # false — подписка отключена
