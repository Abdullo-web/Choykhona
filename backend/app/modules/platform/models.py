"""Настройки всей программы (цена подписки, пробный срок, контакты на сайте) и оплаты подписок чайханами."""
from datetime import date

from sqlalchemy import BigInteger, Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, CreatedAtMixin
from app.modules.tenants.models import Tenant


class PlatformSettings(Base):
    """Одна строка (id = 1). Меняет хозяин программы в админке; цена и контакты сразу видны на сайте."""

    __tablename__ = "platform_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    price_month: Mapped[int] = mapped_column(BigInteger, default=0)  # цена подписки в месяц, дирамы (0 — не показывать)
    trial_months: Mapped[int] = mapped_column(default=3)  # бесплатно после регистрации
    signup_open: Mapped[bool] = mapped_column(default=True)  # можно регистрироваться на сайте
    phone: Mapped[str] = mapped_column(String(30), default="")
    whatsapp: Mapped[str] = mapped_column(String(30), default="")
    telegram: Mapped[str] = mapped_column(String(60), default="")


class SubscriptionPayment(CreatedAtMixin, Base):
    """Чайхана заплатила за подписку — срок продлевается на months месяцев."""

    __tablename__ = "subscription_payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    amount: Mapped[int] = mapped_column(BigInteger)  # дирамы
    months: Mapped[int] = mapped_column()
    method: Mapped[str] = mapped_column(String(10))
    date: Mapped[date] = mapped_column(Date)
    comment: Mapped[str] = mapped_column(String(200), default="")
    paid_until_after: Mapped[date] = mapped_column(Date)  # до какого числа стало оплачено
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))

    tenant: Mapped[Tenant] = relationship(lazy="joined")
