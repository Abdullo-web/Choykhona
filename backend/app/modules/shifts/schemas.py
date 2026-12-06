"""Данные смены кассира."""
from datetime import date as Date
from datetime import datetime

from pydantic import BaseModel, Field


class MethodSum(BaseModel):
    method: str
    amount: int


class CurrentOut(BaseModel):
    """Открытая смена прямо сейчас (или её нет)."""

    open: bool
    full: bool = True  # false — кассир без права «Видеть все операции»: цифр кассы не видит (пересчёт «вслепую»)
    id: int | None = None
    opened_at: datetime | None = None
    opened_by_name: str | None = None
    opening: int = 0  # было в кассе в начале
    cash_in: int = 0  # наличными пришло за смену
    cash_out: int = 0  # наличными ушло за смену
    expected: int = 0  # должно быть в кассе = начало + пришло − ушло
    sales_count: int = 0  # чеков за смену
    revenue: int = 0  # выручка за смену (без долга и обедов персонала)
    by_method: list[MethodSum] = []  # выручка по способам оплаты


class OpenIn(BaseModel):
    opening: int = Field(ge=0, le=10**12)  # сколько денег в кассе сейчас
    comment: str = Field(default="", max_length=200)


class CloseIn(BaseModel):
    counted: int = Field(ge=0, le=10**12)
    comment: str = Field(default="", max_length=200)
    write_difference: bool = False


class ShiftOut(BaseModel):
    id: int
    date: Date
    opened_at: datetime | None
    opened_by_name: str | None
    closed_at: datetime | None
    closed_by_name: str | None
    opening: int | None
    expected: int | None
    counted: int | None
    difference: int | None  # + излишек, − недостача
    comment: str
    written: bool  # разница записана в «Деньги»
