"""Проверка данных о сотрудниках (что приходит с сайта и что уходит на сайт)."""
import re
from datetime import time
from typing import Literal

from pydantic import BaseModel, Field, field_serializer, field_validator

from app.core.permissions import PERMISSIONS

Role = Literal["owner", "admin", "manager", "helper", "user"]

# Латиница или кириллица (включая таджикские Ӣ Ӯ Ҳ Ҷ Қ Ғ), цифры, от 3 символов.
LOGIN_PATTERN = re.compile(r"^[0-9A-Za-zЀ-ӿ]{3,32}$")
PASSWORD_MIN = 6


def validate_login(value: str) -> str:
    value = value.strip()
    if not LOGIN_PATTERN.match(value):
        raise ValueError("login_invalid")
    return value


def validate_name(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("name_required")
    return value


def validate_permissions(value: list[str] | None) -> list[str] | None:
    if value is not None and not set(value) <= set(PERMISSIONS):
        raise ValueError("unknown_permission")
    return value


class UserCreate(BaseModel):
    name: str = Field(max_length=80)
    login: str
    password: str = Field(min_length=PASSWORD_MIN, max_length=128)
    role: Role
    permissions: list[str] | None = None  # пусто — по умолчанию для роли
    shift_start: time | None = None
    shift_end: time | None = None
    is_active: bool = True

    _login = field_validator("login")(validate_login)
    _name = field_validator("name")(validate_name)
    _perms = field_validator("permissions")(validate_permissions)


class UserUpdate(BaseModel):
    """Все поля необязательные: меняется только то, что прислали."""

    name: str | None = Field(default=None, max_length=80)
    login: str | None = None
    password: str | None = Field(default=None, min_length=PASSWORD_MIN, max_length=128)
    role: Role | None = None
    permissions: list[str] | None = None
    shift_start: time | None = None
    shift_end: time | None = None
    is_active: bool | None = None

    _login = field_validator("login")(lambda v: None if v is None else validate_login(v))
    _name = field_validator("name")(lambda v: None if v is None else validate_name(v))
    _perms = field_validator("permissions")(validate_permissions)


class UserOut(BaseModel):
    id: int
    name: str
    login: str
    role: Role
    permissions: list[str]
    is_custom: bool  # галочки отличаются от стандартных для роли (пометка ✎)
    shift_start: time | None
    shift_end: time | None
    is_active: bool

    @field_serializer("shift_start", "shift_end")
    def _hhmm(self, value: time | None) -> str | None:
        return value.strftime("%H:%M") if value else None


class RoleInfo(BaseModel):
    key: Role
    permissions: list[str]


class RolesOut(BaseModel):
    permissions: list[str]  # все 18 прав по порядку
    roles: list[RoleInfo]  # права по умолчанию для каждой роли
