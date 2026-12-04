"""Проверка данных склада. Деньги — в дирамах, количество — число с точностью до 0,001."""
from datetime import date as Date
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator

Unit = Literal["kg", "g", "l", "pcs", "pack", "box", "sack"]
MoveType = Literal["in", "out", "writeoff"]  # что можно записать вручную
AnyMoveType = Literal["in", "out", "writeoff", "sale", "cook"]  # sale — списание по продаже
Method = Literal["cash", "alif", "dc", "km", "other"]
Qty = Annotated[Decimal, Field(gt=0, le=Decimal("1000000000"), decimal_places=3)]
MinQty = Annotated[Decimal, Field(ge=0, le=Decimal("1000000000"), decimal_places=3)]


def _name(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("name_required")
    return value


class ProductCreate(BaseModel):
    name_ru: str = Field(max_length=80)
    name_tj: str = Field(max_length=80)
    unit: Unit
    min_qty: MinQty = Decimal(0)
    shelf_days: int | None = Field(default=None, ge=1, le=3650)

    _ru = field_validator("name_ru")(_name)
    _tj = field_validator("name_tj")(_name)


class ProductUpdate(BaseModel):
    name_ru: str | None = Field(default=None, max_length=80)
    name_tj: str | None = Field(default=None, max_length=80)
    unit: Unit | None = None
    min_qty: MinQty | None = None
    shelf_days: int | None = Field(default=None, ge=1, le=3650)
    is_active: bool | None = None

    _ru = field_validator("name_ru")(lambda v: None if v is None else _name(v))
    _tj = field_validator("name_tj")(lambda v: None if v is None else _name(v))


class ProductOut(BaseModel):
    id: int
    name_ru: str
    name_tj: str
    unit: Unit
    min_qty: float
    shelf_days: int | None
    is_active: bool
    remaining: float
    low: bool  # остаток ≤ минимального
    last_price: int | None  # только с правом «Видеть цены закупки»
    value: int | None  # остаток × последняя цена


class StockOverviewOut(BaseModel):
    products: list[ProductOut]
    stock_value: int | None  # стоимость склада — только с правом «цены»


class Batch(BaseModel):
    date: Date  # день закупки
    qty_left: float
    days_left: int | None  # сколько дней осталось до порчи (пусто — не портится)


class ExpiringBatch(BaseModel):
    """«Проверьте срок»: партия, которая испортится сегодня / завтра или уже просрочена."""

    product_id: int
    name_ru: str
    name_tj: str
    unit: Unit
    qty_left: float
    bought_days_ago: int
    days_left: int  # 1 — завтра, 0 — сегодня, меньше нуля — просрочено


class MoveCreate(BaseModel):
    type: MoveType
    product_id: int
    qty: Qty
    unit_price: int | None = Field(default=None, ge=0, le=100_000_000_000)  # только приход, дирамы
    date: Date | None = None  # пусто — сегодня
    comment: str = Field(default="", max_length=200)
    paid_from_cash: bool = False  # приход без поставщика: «Оплачено из кассы (записать как расход)»
    supplier_id: int | None = None  # приход: поставщик (необязательно)
    pay_mode: Literal["now", "debt", "partial"] = "now"  # с поставщиком: сразу / в долг / частично
    paid_now: int | None = Field(default=None, ge=0)  # «частично»: сколько отдали сейчас, дирамы
    method: Method = "cash"
    photo: str | None = Field(default=None, max_length=8_000_000)  # фото чека: data:image/jpeg;base64,...


class MoveOut(BaseModel):
    id: int
    type: AnyMoveType
    product_id: int
    product_ru: str
    product_tj: str
    unit: Unit
    qty: float
    unit_price: int | None
    total: int | None
    date: Date
    created_at: datetime
    author_name: str
    comment: str
    paid: bool  # записан расход «Закупка продуктов»
    supplier_id: int | None
    supplier_name: str | None
    paid_now: int | None  # с поставщиком: сколько отдали сразу (остальное — долг); только с правом «цены»
    has_photo: bool
    can_delete: bool


class DishUse(BaseModel):
    """На какое блюдо ушёл продукт за день (по рецепту): «Самбуса ×6 — 0,75 кг»."""
    name_ru: str
    name_tj: str
    portions: float
    qty: float


class SalesDayProduct(BaseModel):
    product_id: int
    name_ru: str
    name_tj: str
    unit: Unit
    qty: float
    dishes: list[DishUse] = []


class SalesDay(BaseModel):
    """«Продажа блюд · N прод.» — все списания по продажам за день одной строкой."""

    date: Date
    sales_count: int
    products: list[SalesDayProduct]


class KazanItemMove(BaseModel):
    product_id: int
    name_ru: str
    name_tj: str
    unit: Unit
    qty: float


class KazanMove(BaseModel):
    """Казан одной строкой: «Казан: Манту · 9 продуктов», внутри — что списали."""
    id: int
    date: Date
    created_at: datetime
    dish_ru: str
    dish_tj: str
    portions: int
    author_name: str
    items: list[KazanItemMove]


class MovesOut(BaseModel):
    moves: list[MoveOut]  # приходы, расходы, списания
    sales_days: list[SalesDay]
    kazans: list[KazanMove] = []


class ProductDetailOut(BaseModel):
    product: ProductOut
    batches: list[Batch]
    history: list[MoveOut]
