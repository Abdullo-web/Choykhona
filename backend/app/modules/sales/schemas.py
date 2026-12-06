"""Проверка данных продажи. Цены берутся из меню на сервере — с сайта приходят только блюда и количество."""
from datetime import date as Date
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.modules.loyalty.schemas import SaleStamps

Method = Literal["cash", "alif", "dc", "km", "other"]
Kind = Literal["paid", "credit", "staff"]


class LineIn(BaseModel):
    dish_id: int
    half: bool = False  # ½ порции
    qty: int = Field(ge=1, le=500)


class SaleCreate(BaseModel):
    lines: list[LineIn] = Field(min_length=1, max_length=100)
    kind: Kind = "paid"  # paid — оплатили, credit — в долг, staff — обед персонала
    method: Method | None = None  # для paid
    guest_id: int | None = None  # для credit
    guests_count: int | None = Field(default=None, ge=1, le=500)
    comment: str = Field(default="", max_length=200)
    card_id: int | None = None  # карта гостя — за блюда из её списка ставятся штампы
    # Взяли меньше, чем по меню (только «оплатили сразу»): сколько реально взяли и почему
    received: int | None = Field(default=None, ge=0)
    discount_reason: str = Field(default="", max_length=80)

    @model_validator(mode="after")
    def _check(self):
        if self.kind == "paid" and not self.method:
            raise ValueError("method_required")
        if self.received is not None and self.kind != "paid":
            raise ValueError("discount_only_paid")
        if self.kind == "credit" and not self.guest_id:
            raise ValueError("guest_required")
        return self


class LineOut(BaseModel):
    dish_id: int
    name_ru: str
    name_tj: str
    half: bool
    qty: int
    unit_price: int
    line_total: int


class WrittenOff(BaseModel):
    product_id: int
    name_ru: str
    name_tj: str
    unit: str
    qty: float


class Shortage(BaseModel):
    """«На складе не хватило»: сколько нужно было и сколько списали."""

    name_ru: str
    name_tj: str
    unit: str
    needed: float
    written: float


class SaleOut(BaseModel):
    id: int
    date: Date
    created_at: datetime
    kind: Kind
    method: Method | None
    guest_id: int | None
    guest_name: str | None
    guests_count: int | None
    comment: str
    total: int  # сколько реально взяли
    discount: int = 0  # на сколько меньше, чем по меню
    discount_reason: str = ""
    cost: int | None  # только с правом «цены закупки»
    author_name: str
    lines: list[LineOut]
    can_delete: bool


class SaleDetailOut(SaleOut):
    written_off: list[WrittenOff]


class SaleCreatedOut(BaseModel):
    sale: SaleOut
    shortage: list[Shortage]
    loyalty: SaleStamps | None = None
