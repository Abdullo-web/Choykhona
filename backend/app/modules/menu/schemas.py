"""Проверка данных меню. Цены — в дирамах, количества — до 0,001."""
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Section = Literal["combo", "plov", "shashlik", "soups", "hot", "salads", "bakery", "tea", "drinks", "sweets", "other"]
RecipeMode = Literal["portion", "kazan"]
Qty = Annotated[Decimal, Field(gt=0, le=Decimal("1000000"), decimal_places=3)]
Price = Annotated[int, Field(ge=0, le=100_000_000_000)]


def _name(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("name_required")
    return value


class RecipeItemIn(BaseModel):
    product_id: int
    qty: Qty  # на 1 порцию или на весь казан


class ComboItemIn(BaseModel):
    dish_id: int
    qty: int = Field(ge=1, le=100)


class DishIn(BaseModel):
    """Блюдо целиком: при сохранении рецепт / состав комбо заменяются полностью."""

    name_ru: str = Field(max_length=80)
    name_tj: str = Field(max_length=80)
    section: Section
    price: Price
    half_price: Price | None = None  # пусто — «½ порции» не продаём
    recipe_mode: RecipeMode = "portion"
    kazan_portions: int | None = Field(default=None, ge=1, le=10000)
    recipe: list[RecipeItemIn] = Field(default_factory=list, max_length=60)
    combo: list[ComboItemIn] = Field(default_factory=list, max_length=30)
    to_kitchen: bool | None = None  # пусто — по разделу (чай и напитки не идут на кухню)
    is_active: bool = True

    _ru = field_validator("name_ru")(_name)
    _tj = field_validator("name_tj")(_name)

    @model_validator(mode="after")
    def _check(self):
        if self.recipe_mode == "kazan" and self.section != "combo" and self.recipe and not self.kazan_portions:
            raise ValueError("kazan_portions_required")
        if len({r.product_id for r in self.recipe}) != len(self.recipe):
            raise ValueError("duplicate_product")
        if len({c.dish_id for c in self.combo}) != len(self.combo):
            raise ValueError("duplicate_dish")
        return self


class RecipeItemOut(BaseModel):
    product_id: int
    name_ru: str
    name_tj: str
    unit: str
    qty: float  # как ввели
    per_portion: float  # на 1 порцию
    cost: int | None  # стоимость на порцию — только с правом «цены»


class ComboItemOut(BaseModel):
    dish_id: int
    name_ru: str
    name_tj: str
    qty: int
    price: int


class DishOut(BaseModel):
    id: int
    name_ru: str
    name_tj: str
    section: Section
    price: int
    half_price: int | None
    recipe_mode: RecipeMode
    kazan_portions: int | None
    to_kitchen: bool
    is_active: bool
    is_combo: bool
    has_recipe: bool  # для комбо — есть ли состав
    missing_price: bool  # в рецепте есть продукт без цены закупки
    # Себестоимость и прибыль с порции — только с правом «Видеть цены закупки»
    cost: int | None
    profit: int | None
    profit_pct: float | None
    separate_price: int | None  # комбо: «по отдельности стоило бы»
    recipe: list[RecipeItemOut]
    combo: list[ComboItemOut]


class MenuProduct(BaseModel):
    """Продукт для рецепта (цена — только с правом «цены»)."""

    id: int
    name_ru: str
    name_tj: str
    unit: str
    last_price: int | None
