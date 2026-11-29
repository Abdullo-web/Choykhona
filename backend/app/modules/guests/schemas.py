"""Проверка данных о гостях-должниках. Суммы — в дирамах."""
from datetime import date as Date
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Method = Literal["cash", "alif", "dc", "km", "other"]


def _name(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("name_required")
    return value


class GuestCreate(BaseModel):
    name: str = Field(max_length=80)
    phone: str = Field(default="", max_length=30)

    _name = field_validator("name")(_name)


class GuestUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    phone: str | None = Field(default=None, max_length=30)
    is_active: bool | None = None

    _name = field_validator("name")(lambda v: None if v is None else _name(v))


class GuestOut(BaseModel):
    id: int
    name: str
    phone: str
    is_active: bool
    debt: int  # должен нам (меньше нуля — переплата)
    debt_since: Date | None


class GuestsListOut(BaseModel):
    guests: list[GuestOut]
    total_debt: int  # «Гости должны нам»


class GuestPaymentCreate(BaseModel):
    amount: int = Field(gt=0, le=100_000_000_000)
    method: Method = "cash"
    date: Date | None = None


class GuestHistoryItem(BaseModel):
    kind: Literal["sale", "payment"]
    id: int
    date: Date
    created_at: datetime
    lines_ru: str  # «Оши палов ×2, Чай ×1» — для продажи
    lines_tj: str
    amount: int
    method: Method | None
    author_name: str
    can_delete: bool  # только у оплат


class GuestDetailOut(BaseModel):
    guest: GuestOut
    history: list[GuestHistoryItem]
