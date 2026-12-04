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

# Пароли, которые подбирают первыми. Сравниваем маленькими буквами.
COMMON_PASSWORDS = {
    "123456", "1234567", "12345678", "123456789", "1234567890", "654321", "987654321", "123123", "123321",
    "112233", "121212", "123654", "qwerty", "qwerty1", "qwerty12", "qwerty123", "qwertyu", "qwertyui", "asdfgh",
    "zxcvbn", "password", "password1", "passw0rd", "abc123", "abcdef", "1q2w3e", "1q2w3e4r", "q1w2e3", "iloveyou",
    "admin1", "admin123", "parol", "parol1", "parol123", "пароль", "йцукен", "чайхана", "chaikhana", "choyxona",
}


def validate_password(value: str, login: str | None = None) -> str:
    """Пароль: не из списка самых простых, не один и тот же знак, не ряд цифр подряд и не равен логину."""
    low = value.lower()
    digits_in_row = low.isdigit() and all(int(b) - int(a) in (1, -1) for a, b in zip(low, low[1:]))
    if low in COMMON_PASSWORDS or len(set(low)) == 1 or digits_in_row:
        raise ValueError("password_weak")
    if login and low == login.strip().lower():
        raise ValueError("password_same_as_login")
    return value


def _check_password(value: str | None, info) -> str | None:
    """Для field_validator: логин берём из уже проверенных полей той же формы (если он там есть)."""
    if value is None:
        return value
    return validate_password(value, info.data.get("login"))


def validate_login(value: str) -> str:
    value = value.strip()
    if not LOGIN_PATTERN.match(value):
        raise ValueError("login_invalid")
    return value


PHONE_CHARS = re.compile(r"^\+?[\d\s\-()]+$")


def validate_phone(value: str) -> str:
    """Телефон: только цифры, пробелы, «+», «-», скобки; от 9 до 15 цифр. Пусто — можно (где телефон не обязателен)."""
    value = " ".join(value.split())
    if not value:
        return value
    digits = sum(ch.isdigit() for ch in value)
    if not PHONE_CHARS.match(value) or not 9 <= digits <= 15:
        raise ValueError("phone_invalid")
    return value


PLACE_PATTERN = re.compile(r"^[\w\s.,'«»\"()№#/\-]+$")


def validate_person_name(value: str) -> str:
    """Имя человека: буквы (можно пробел, дефис, апостроф), от 2 букв, без цифр."""
    value = " ".join(value.split())
    if sum(ch.isalpha() for ch in value) < 2 or any(ch.isdigit() for ch in value) or not re.fullmatch(r"[\w\s'\-.]+", value):
        raise ValueError("person_name_invalid")
    return value


def validate_city(value: str) -> str:
    """Город: только буквы, пробел, дефис, точка, апостроф (пусто — можно, где город не обязателен).
    «@@ab!!» или «123» — не город."""
    value = " ".join(value.split())
    if value and (sum(ch.isalpha() for ch in value) < 2 or not all(ch.isalpha() or ch in " -.'’" for ch in value)):
        raise ValueError("city_invalid")
    return value


def validate_place_name(value: str) -> str:
    """Название чайханы: от 2 букв или цифр, знаки — только обычные для названий («Роҳат», №5, Sim-Sim)."""
    value = " ".join(value.split())
    if sum(ch.isalnum() for ch in value) < 2:
        raise ValueError("tenant_name_required")
    if not PLACE_PATTERN.match(value.replace("!", "").replace("&", "").replace("+", "")):
        raise ValueError("tenant_name_invalid")
    return value


def validate_address(value: str) -> str:
    """Адрес: от 5 символов, есть буквы (улица) — «frjv» или «123» не адрес."""
    value = " ".join(value.split())
    if len(value) < 5 or sum(ch.isalpha() for ch in value) < 3 or not PLACE_PATTERN.match(value):
        raise ValueError("address_invalid")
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
    _password = field_validator("password")(_check_password)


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
    _password = field_validator("password")(_check_password)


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
