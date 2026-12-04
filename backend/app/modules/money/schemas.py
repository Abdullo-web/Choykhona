"""Проверка данных о деньгах. Сумма приходит и уходит в дирамах (целое число)."""
from datetime import date as Date
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Method = Literal["cash", "alif", "dc", "km", "other"]
MoneyType = Literal["income", "expense"]
MAX_AMOUNT = 100_000_000_000  # 1 млрд сомони — защита от опечаток


class TransactionCreate(BaseModel):
    type: MoneyType
    amount: int = Field(gt=0, le=MAX_AMOUNT)
    category_id: int
    method: Method
    date: Date | None = None  # пусто — сегодня
    comment: str = Field(default="", max_length=200)


class TransactionOut(BaseModel):
    id: int
    type: MoneyType
    amount: int
    category_id: int
    category_ru: str
    category_tj: str
    method: Method
    date: Date
    created_at: datetime
    author_id: int
    author_name: str
    comment: str
    # manual — записан вручную; stock — приходом товара; supplier — оплатой поставщику.
    # Не manual удаляются только там, где созданы.
    source: Literal["manual", "stock", "supplier", "sale", "guest", "payroll", "shift"]
    can_delete: bool


class Totals(BaseModel):
    income: int
    expense: int
    income_count: int
    expense_count: int


class MoneyListOut(BaseModel):
    items: list[TransactionOut]
    totals: Totals | None  # только для тех, кто видит все операции
    today: Date  # сегодня по времени чайханы (для выбора даты на сайте)


class Balance(BaseModel):
    method: Method
    amount: int
