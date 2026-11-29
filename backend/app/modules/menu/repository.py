"""Работа с таблицами меню. Всё — внутри своей чайханы."""
from __future__ import annotations

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.modules.menu.models import ComboItem, Dish, RecipeItem


class DishRepository:
    def __init__(self, db: Session):
        self.db = db

    def list(self, tenant_id: int, include_hidden: bool) -> list[Dish]:
        query = select(Dish).where(Dish.tenant_id == tenant_id)
        if not include_hidden:
            query = query.where(Dish.is_active.is_(True))
        return list(self.db.scalars(query.order_by(Dish.name_ru)))

    def get(self, tenant_id: int, dish_id: int) -> Dish | None:
        return self.db.scalar(select(Dish).where(Dish.id == dish_id, Dish.tenant_id == tenant_id))

    def in_any_combo(self, dish_id: int) -> bool:
        return self.db.scalar(select(exists().where(ComboItem.dish_id == dish_id)))

    def product_in_recipes(self, product_id: int) -> bool:
        return self.db.scalar(select(exists().where(RecipeItem.product_id == product_id)))

    def add(self, dish: Dish) -> Dish:
        self.db.add(dish)
        self.db.flush()
        return dish

    def delete(self, dish: Dish) -> None:
        self.db.delete(dish)
