"""Журнал входов: кто, когда, результат, IP, устройство."""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.modules.users.models import User

# Результаты входа
LOGIN_OK = "login"
LOGOUT = "logout"
WRONG_PASSWORD = "wrong_password"
ACCESS_DISABLED = "access_disabled"
OUTSIDE_SHIFT = "outside_shift"


class LoginLog(Base):
    __tablename__ = "login_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    # tenant_id пустой, если логин вообще не найден — такие записи не видит ни одна чайхана.
    tenant_id: Mapped[int | None] = mapped_column(ForeignKey("tenants.id"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    login: Mapped[str] = mapped_column(String(64), index=True)  # введённый логин, маленькими буквами
    result: Mapped[str] = mapped_column(String(20))
    ip: Mapped[str] = mapped_column(String(64), default="")
    device: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)

    user: Mapped[User | None] = relationship(lazy="joined")


class ActionLog(Base):
    """Журнал действий: кто, что, когда, с какого IP. Подробности (data) хранятся как есть —
    сайт сам собирает из них понятный текст на русском или таджикском."""

    __tablename__ = "action_logs"
    __table_args__ = (Index("ix_action_logs_tenant_created", "tenant_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(40))  # money_create, sale_delete, user_update ...
    is_change: Mapped[bool] = mapped_column(default=False)  # удаление или изменение (для галочки)
    data: Mapped[dict] = mapped_column(JSONB, default=dict)
    ip: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped[User] = relationship(lazy="joined")
