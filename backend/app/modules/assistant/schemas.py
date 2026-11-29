"""Помощник: список покупок на завтра и советы. Тексты советов собирает сайт по kind (на RU / TJ)."""
from datetime import date as Date
from typing import Any

from pydantic import BaseModel


class BuyRow(BaseModel):
    product_id: int
    name_ru: str
    name_tj: str
    unit: str
    daily: float  # уходит в день ≈
    remaining: float  # осталось
    buy: float  # сколько купить
    approx_sum: int | None  # примерно на сумму — только с правом «цены»


class BuyPlan(BaseModel):
    tomorrow: Date
    load_percent: int  # завтра гостей обычно больше (+) или меньше (−) на N%
    rows: list[BuyRow]
    total: int | None


class Tip(BaseModel):
    kind: str  # raise_price, loss, offer_more, not_sold, no_recipe, most_spoiled, peak_hour, quiet_hours,
    #            no_purchase_price, cheaper, expiring, guests_owe, supplier_debts
    data: dict[str, Any]


class AssistantOut(BaseModel):
    plan: BuyPlan
    tips: list[Tip] | None  # только с правом «Отчёты»
