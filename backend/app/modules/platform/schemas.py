"""Админка хозяина программы: обзор, чайханы (адрес, телефон, срок), оплаты подписок, настройки;
регистрация новой чайханы на сайте."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.modules.money.schemas import Method
from app.modules.users.schemas import (
    PASSWORD_MIN, _check_password, validate_address, validate_city, validate_login, validate_name, validate_person_name,
    validate_phone, validate_place_name,
)

Status = Literal["trial", "paid", "soon", "expired", "unlimited", "off"]


class TenantRow(BaseModel):
    id: int
    name: str
    city: str
    address: str
    phone: str
    whatsapp: str
    note: str
    source: str  # admin | signup
    created_at: datetime
    is_active: bool
    paid_until: date | None
    days_left: int | None  # < 0 — подписка закончилась
    status: Status
    paid_total: int  # сколько всего заплатили за подписку, дирамы
    owner_id: int | None
    owner_name: str | None
    owner_login: str | None
    users: int
    sales_30d: int
    revenue_30d: int
    last_sale_at: datetime | None
    is_mine: bool
    verify_status: str = "approved"  # draft | pending | approved | rejected


class TenantCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    city: str = Field(default="", max_length=60)
    address: str = Field(default="", max_length=200)
    phone: str = Field(default="", max_length=30)
    whatsapp: str = Field(default="", max_length=30)
    owner_name: str = Field(max_length=80)
    login: str
    password: str = Field(min_length=PASSWORD_MIN, max_length=128)
    paid_until: date | None = None

    _login = field_validator("login")(validate_login)
    _name = field_validator("owner_name")(validate_name)
    _phone = field_validator("phone", "whatsapp")(validate_phone)
    _city = field_validator("city")(validate_city)
    _password = field_validator("password")(_check_password)


class TenantUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    city: str | None = Field(default=None, max_length=60)
    address: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=30)
    whatsapp: str | None = Field(default=None, max_length=30)
    note: str | None = Field(default=None, max_length=300)
    is_active: bool | None = None
    paid_until: date | None = None
    no_limit: bool = False  # true — убрать срок (бессрочно)

    @field_validator("phone", "whatsapp")
    @classmethod
    def _phone(cls, value: str | None) -> str | None:
        return None if value is None else validate_phone(value)

    @field_validator("city")
    @classmethod
    def _city(cls, value: str | None) -> str | None:
        return None if value is None else validate_city(value)


class StaffRow(BaseModel):
    """Сотрудник чайханы (для админки): кто, роль, доступ, когда входил последний раз."""

    id: int
    name: str
    login: str
    role: str
    is_active: bool
    last_login_at: datetime | None


class StaffUpdate(BaseModel):
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=PASSWORD_MIN, max_length=128)


class DeleteIn(BaseModel):
    confirm_name: str  # для защиты: впишите название чайханы


class ExtendIn(BaseModel):
    months: int = Field(ge=1, le=36)


class PaymentIn(BaseModel):
    months: int = Field(ge=1, le=36)
    amount: int = Field(ge=0, le=10**12)
    method: Method = "cash"
    comment: str = Field(default="", max_length=200)


class PaymentOut(BaseModel):
    id: int
    tenant_id: int
    tenant_name: str
    amount: int
    months: int
    method: str
    date: date
    comment: str
    paid_until_after: date


class ResetPasswordIn(BaseModel):
    password: str = Field(min_length=PASSWORD_MIN, max_length=128)

    _password = field_validator("password")(_check_password)


class SettingsIO(BaseModel):
    price_month: int = Field(default=0, ge=0, le=10**12)
    trial_months: int = Field(default=3, ge=0, le=24)
    signup_open: bool = True
    phone: str = Field(default="", max_length=30)
    whatsapp: str = Field(default="", max_length=30)
    telegram: str = Field(default="", max_length=60)


class Todo(BaseModel):
    """Дело на сегодня для хозяина программы — одна строка «Обзора»."""

    kind: str  # verify | soon | expired | inactive | chat
    tenant_id: int | None = None
    tenant_name: str = ""
    phone: str = ""
    n: int = 0  # дней осталось / дней назад / непрочитанных


class OverviewOut(BaseModel):
    tenants: int  # работают (не отключены)
    trial: int
    paid: int
    soon: int  # кончается за 7 дней
    expired: int
    off: int
    signups_7d: int
    signups_30d: int
    income_month: int  # оплаты подписок в этом месяце
    income_prev_month: int
    recent: list[TenantRow]  # последние зарегистрированные
    todo: list[Todo] = []  # что сделать сегодня: проверить, позвонить, ответить


# ---------- Сайт: регистрация новой чайханы ----------

class PublicInfo(BaseModel):
    price_month: int
    trial_months: int
    signup_open: bool
    phone: str
    whatsapp: str
    telegram: str


class SignupIn(BaseModel):
    """Каждое поле проверяется отдельно: город — буквы, адрес — улица, имя — буквы, телефон и WhatsApp — номера."""

    tenant_name: str = Field(min_length=1, max_length=120)
    city: str = Field(max_length=60)
    address: str = Field(max_length=200)
    owner_name: str = Field(max_length=80)
    phone: str = Field(max_length=30)
    whatsapp: str = Field(default="", max_length=30)  # пусто — тот же, что телефон
    login: str
    password: str = Field(min_length=PASSWORD_MIN, max_length=128)

    _login = field_validator("login")(validate_login)
    _name = field_validator("owner_name")(validate_person_name)
    _address = field_validator("address")(validate_address)
    _password = field_validator("password")(_check_password)

    @field_validator("city")
    @classmethod
    def _city(cls, value: str) -> str:
        value = validate_city(value)
        if not value:
            raise ValueError("city_required")
        return value

    @field_validator("whatsapp")
    @classmethod
    def _whatsapp(cls, value: str) -> str:
        try:
            return validate_phone(value)
        except ValueError:
            raise ValueError("whatsapp_invalid") from None

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str) -> str:
        value = validate_phone(value)
        if not value:
            raise ValueError("phone_required")  # при регистрации телефон обязателен — по нему с вами свяжутся
        return value

    _tenant = field_validator("tenant_name")(validate_place_name)

