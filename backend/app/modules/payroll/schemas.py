"""Проверка данных зарплаты."""
from datetime import date as Date
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.money.schemas import Method

Kind = Literal["accrual", "advance", "payment", "penalty"]


class EntryIn(BaseModel):
    kind: Kind
    amount: int = Field(gt=0, le=10**12)
    date: Date | None = None
    comment: str = Field(default="", max_length=200)
    method: Method | None = None  # для аванса и выдачи; по умолчанию наличные


class SalaryIn(BaseModel):
    salary_month: int | None = Field(default=None, ge=0, le=10**12)


class EntryOut(BaseModel):
    id: int
    kind: Kind
    amount: int
    date: Date
    comment: str
    method: str | None
    author_name: str
    created_at: datetime


class EmployeeOut(BaseModel):
    user_id: int
    name: str
    role: str
    salary_month: int | None
    accrued: int  # начислено всего
    paid: int  # выдано всего (авансы + зарплата)
    penalties: int
    balance: int  # > 0 — должны сотруднику, < 0 — выдали больше (переплата)
    advances_this_month: int


class EmployeeDetailOut(EmployeeOut):
    entries: list[EntryOut]
