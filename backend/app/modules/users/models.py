"""Таблица сотрудников (включая владельца)."""
from datetime import time

from sqlalchemy import ARRAY, BigInteger, ForeignKey, Index, String, Time, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, CreatedAtMixin
from app.modules.tenants.models import Tenant


class User(CreatedAtMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        # Логин уникален на весь сервер (среди не удалённых), регистр не важен.
        Index("uq_users_login_lower_active", "login_lower", unique=True, postgresql_where=text("NOT is_deleted")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    login: Mapped[str] = mapped_column(String(32))  # как ввели (для показа)
    login_lower: Mapped[str] = mapped_column(String(32))  # маленькими буквами (для поиска)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))
    permissions: Mapped[list[str]] = mapped_column(ARRAY(String(32)), default=list)
    shift_start: Mapped[time | None] = mapped_column(Time)
    shift_end: Mapped[time | None] = mapped_column(Time)
    is_active: Mapped[bool] = mapped_column(default=True)  # галочка «Доступ включён»
    is_deleted: Mapped[bool] = mapped_column(default=False)  # мягкое удаление
    token_version: Mapped[int] = mapped_column(default=0)  # растёт — все входы закрываются
    # Хозяин всей программы: видит панель всех чайхан (ставится командой make-admin)
    is_platform_admin: Mapped[bool] = mapped_column(default=False, server_default="false")
    # Оклад в месяц, дирамы (для «Начислить зарплату»; пусто — не указан)
    salary_month: Mapped[int | None] = mapped_column(BigInteger)

    tenant: Mapped[Tenant] = relationship(lazy="joined")
