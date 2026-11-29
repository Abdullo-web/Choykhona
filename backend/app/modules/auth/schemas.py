"""Проверка данных для входа, первого запуска и смены пароля."""
from pydantic import BaseModel, Field, field_validator

from app.modules.users.schemas import PASSWORD_MIN, UserOut, validate_login, validate_name


class SetupIn(BaseModel):
    """Первый запуск: создаётся первая чайхана и её владелец."""

    name: str = Field(max_length=80)
    login: str
    password: str = Field(min_length=PASSWORD_MIN, max_length=128)
    tenant_name: str = Field(default="Чайхана", max_length=120)

    _login = field_validator("login")(validate_login)
    _name = field_validator("name")(validate_name)


class LoginIn(BaseModel):
    login: str = Field(max_length=64)
    password: str = Field(max_length=128)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(min_length=PASSWORD_MIN, max_length=128)


class SetupStatusOut(BaseModel):
    needs_setup: bool


class TenantOut(BaseModel):
    id: int
    name: str


class MeOut(BaseModel):
    user: UserOut
    tenant: TenantOut
