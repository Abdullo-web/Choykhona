"""Подключение к PostgreSQL и базовый класс для моделей таблиц."""
from collections.abc import Iterator
from datetime import datetime

from sqlalchemy import DateTime, create_engine, func
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    """Базовый класс всех таблиц."""


class CreatedAtMixin:
    """Добавляет колонку created_at — когда запись создана."""

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


def get_db() -> Iterator[Session]:
    """Сессия базы на один запрос. Если запрос упал до commit — все изменения отменяются."""
    with SessionLocal() as db:
        yield db
