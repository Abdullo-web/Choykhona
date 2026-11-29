"""Проверка данных о поставщиках и оплатах. Суммы — в дирамах."""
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


class SupplierCreate(BaseModel):
    name: str = Field(max_length=80)
    phone: str = Field(default="", max_length=30)
    comment: str = Field(default="", max_length=200)

    _name = field_validator("name")(_name)


class SupplierUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    phone: str | None = Field(default=None, max_length=30)
    comment: str | None = Field(default=None, max_length=200)
    is_active: bool | None = None

    _name = field_validator("name")(lambda v: None if v is None else _name(v))


class SupplierName(BaseModel):
    """Для окна «Приход»: без права «Поставщики» видны только имена."""

    id: int
    name: str


class SupplierOut(BaseModel):
    id: int
    name: str
    phone: str
    comment: str
    is_active: bool
    debt: int  # мы должны (меньше нуля — переплата)
    debt_since: Date | None  # с какого числа долг
    last_purchase: Date | None


class SuppliersListOut(BaseModel):
    suppliers: list[SupplierOut]
    total_debt: int  # «Долги поставщикам» — сумма положительных долгов


class PaymentCreate(BaseModel):
    amount: int = Field(gt=0, le=100_000_000_000)
    method: Method = "cash"
    date: Date | None = None  # пусто — сегодня
    comment: str = Field(default="", max_length=200)


class HistoryItem(BaseModel):
    kind: Literal["purchase", "payment"]
    id: int  # id движения склада или оплаты
    date: Date
    created_at: datetime
    title: str  # «Баранина 10 кг» / «Оплата долга»
    title_tj: str
    amount: int  # закупка: полная сумма; оплата: сколько отдали
    paid_now: int | None  # закупка: сколько отдали сразу
    method: Method | None
    author_name: str
    can_delete: bool  # только у оплат


class PricePoint(BaseModel):
    date: Date
    unit_price: int


class ProductPrices(BaseModel):
    product_id: int
    name_ru: str
    name_tj: str
    unit: str
    points: list[PricePoint]  # от новых к старым


class SupplierDetailOut(BaseModel):
    supplier: SupplierOut
    history: list[HistoryItem]  # от новых к старым
    prices: list[ProductPrices]
