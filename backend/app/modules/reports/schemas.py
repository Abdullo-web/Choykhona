"""Данные отчёта за период. Суммы — в дирамах, доли — в процентах."""
from datetime import date as Date

from pydantic import BaseModel


class Totals(BaseModel):
    income: int
    income_count: int
    expense: int
    expense_count: int
    profit: int
    stock_value: int | None  # только с правом «Видеть цены закупки»
    checks: int  # чеков (без обедов персонала)
    avg_check: int  # средний чек


class DayRow(BaseModel):
    date: Date
    income: int
    expense: int
    profit: int


class Share(BaseModel):
    key: str  # способ оплаты / id категории
    name_ru: str
    name_tj: str
    amount: int
    share: float  # %


class StaffRow(BaseModel):
    name: str
    income: int
    expense: int


class DishRow(BaseModel):
    name_ru: str
    name_tj: str
    portions: float  # с учётом половинок (½ = 0,5)
    revenue: int
    profit: int


class StaffLunch(BaseModel):
    count: int
    cost: int  # продукты на сумму


class HourRow(BaseModel):
    hour: int
    checks: int
    top: bool  # один из трёх самых загруженных часов


class WeekdayRow(BaseModel):
    weekday: int  # 0 — понедельник
    avg_checks: float


class StockRow(BaseModel):
    name_ru: str
    name_tj: str
    unit: str
    bought: float
    used: float
    written_off: float


class ReportOut(BaseModel):
    date_from: Date
    date_to: Date
    totals: Totals
    days: list[DayRow]
    methods: list[Share]
    income_categories: list[Share]
    expense_categories: list[Share]
    staff: list[StaffRow]
    dishes: list[DishRow]
    sold_on_credit: int
    staff_lunch: StaffLunch
    hours: list[HourRow]
    weekdays: list[WeekdayRow]
    stock: list[StockRow]
