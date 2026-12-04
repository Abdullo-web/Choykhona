"""Проверка данных закрытия смены."""
from datetime import date as Date
from datetime import datetime

from pydantic import BaseModel, Field


class MethodSum(BaseModel):
    method: str
    amount: int


class PreviewOut(BaseModel):
    """Что видит кассир перед пересчётом."""

    date: Date
    expected_cash: int  # должно быть наличных в кассе
    sales_count: int  # чеков сегодня
    revenue: int  # выручка сегодня (продажи, без долга)
    by_method: list[MethodSum]  # выручка сегодня по способам оплаты
    cash_in: int  # наличные сегодня: пришло
    cash_out: int  # наличные сегодня: ушло
    last_close: "ShiftOut | None"


class ShiftIn(BaseModel):
    counted: int = Field(ge=0, le=10**12)
    comment: str = Field(default="", max_length=200)
    write_difference: bool = False


class ShiftOut(BaseModel):
    id: int
    date: Date
    created_at: datetime
    author_name: str
    expected: int
    counted: int
    difference: int  # + излишек, − недостача
    comment: str
    written: bool  # разница записана в «Деньги»


PreviewOut.model_rebuild()
