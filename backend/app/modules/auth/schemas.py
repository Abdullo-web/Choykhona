"""Проверка данных для входа, первого запуска и смены пароля."""
from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator

from app.modules.users.schemas import PASSWORD_MIN, UserOut, _check_password, validate_login, validate_name


class SetupIn(BaseModel):
    """Первый запуск: создаётся первая чайхана и её владелец."""

    name: str = Field(max_length=80)
    login: str
    password: str = Field(min_length=PASSWORD_MIN, max_length=128)
    tenant_name: str = Field(default="Чайхана", max_length=120)

    _login = field_validator("login")(validate_login)
    _name = field_validator("name")(validate_name)
    _password = field_validator("password")(_check_password)


class LoginIn(BaseModel):
    login: str = Field(max_length=64)
    password: str = Field(max_length=128)


class OwnerPinIn(BaseModel):
    """PIN владельца для опасных действий. pin пустой — PIN убрать."""
    current_password: str = Field(max_length=128)
    pin: str | None = Field(default=None, pattern=r"^\d{4,6}$")


class ChangePasswordIn(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(min_length=PASSWORD_MIN, max_length=128)

    _password = field_validator("new_password")(_check_password)


class SetupStatusOut(BaseModel):
    needs_setup: bool


class TenantOut(BaseModel):
    id: int
    name: str
    paid_until: date | None = None  # подписка оплачена до (пусто — без срока)
    days_left: int | None = None
    has_owner_pin: bool = False  # для удалений и отмен нужен PIN владельца
    verify_status: str = "approved"  # не approved — только экран «Подтверждение чайханы»


class MeOut(BaseModel):
    user: UserOut
    tenant: TenantOut
    platform_admin: bool = False  # хозяин всей программы (панель всех чайхан)
    support_by: str | None = None  # вошёл администратор программы «для помощи» (его имя)


class LoginRow(BaseModel):
    """Вход под моим логином: когда, с какого устройства и IP, удачно или нет."""
    created_at: datetime
    result: str
    device: str
    ip: str
