"""Главная: блоки приходят только тем, у кого есть право на них (иначе — пусто)."""
from pydantic import BaseModel

from app.modules.money.schemas import Balance, TransactionOut
from app.modules.stock.schemas import ExpiringBatch, ProductOut


class DayTotals(BaseModel):
    income: int
    expense: int
    profit: int


class HomeOut(BaseModel):
    today: DayTotals | None  # «Видеть все операции» или «Отчёты»
    balances: list[Balance] | None  # «Отчёты»
    supplier_debt: int | None  # «Поставщики»
    guest_debt: int | None  # «Долги гостей»
    expiring: list[ExpiringBatch] | None  # складские права
    low_stock: list[ProductOut] | None  # складские права
    recent: list[TransactionOut] | None  # деньги: «Последние операции» или «Мои записи за сегодня»
    recent_is_mine: bool  # true — «Мои записи за сегодня»
