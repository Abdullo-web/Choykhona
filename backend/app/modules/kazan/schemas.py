from datetime import date as Date
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field

from app.modules.sales.schemas import Shortage

Qty = Annotated[Decimal, Field(gt=0, le=100000, max_digits=12, decimal_places=3)]


class KazanItemIn(BaseModel):
    product_id: int
    qty: Qty  # сколько взял на весь казан


class KazanIn(BaseModel):
    dish_id: int
    portions: int = Field(ge=1, le=10000)
    items: list[KazanItemIn] = Field(min_length=1, max_length=40)
    comment: str = Field(default="", max_length=200)


class KazanItemOut(BaseModel):
    product_id: int
    name_ru: str
    name_tj: str
    unit: str
    qty: float  # на весь казан
    per_portion: float


class KazanOut(BaseModel):
    id: int
    dish_id: int
    dish_ru: str
    dish_tj: str
    date: Date
    created_at: datetime
    author_name: str
    portions: int
    sold: float  # продано порций этого блюда после закладки (до следующего казана)
    items: list[KazanItemOut]
    cost: int | None  # только с правом «Видеть цены закупки»
    cost_per_portion: int | None
    price: int  # цена порции в меню
    can_delete: bool


class KazanCreatedOut(BaseModel):
    kazan: KazanOut
    shortage: list[Shortage]  # чего на складе не хватило
    switched: bool  # блюдо только что переключено на «списывать при закладке казана»


class DishPrefill(BaseModel):
    """Блюдо для калькулятора: с чего начать (из рецепта) и сколько обычно порций."""
    id: int
    name_ru: str
    name_tj: str
    price: int
    cook_writeoff: bool
    portions: int
    items: list[KazanItemOut]


class ModeIn(BaseModel):
    cook_writeoff: bool
