"""Проверка данных инвентаризации."""
from datetime import date as Date
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class CountIn(BaseModel):
    product_id: int
    counted: Decimal = Field(ge=0, le=10**9, max_digits=14, decimal_places=3)


class InventoryIn(BaseModel):
    lines: list[CountIn] = Field(min_length=1, max_length=500)
    comment: str = Field(default="", max_length=200)


class LineOut(BaseModel):
    product_id: int
    name_ru: str
    name_tj: str
    unit: str
    expected: float
    counted: float
    difference: float  # + излишек, − недостача
    value: int | None  # разница × цена закупки (с правом «цены закупки»)


class InventoryOut(BaseModel):
    id: int
    date: Date
    created_at: datetime
    author_name: str
    comment: str
    lines: list[LineOut]
    changed: int  # сколько товаров с разницей
    loss_value: int | None  # недостача в деньгах (с правом «цены закупки»)
