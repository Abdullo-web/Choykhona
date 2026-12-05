"""Меню: блюда, их рецепты (продукты со склада) и состав комбо (другие блюда). Цены — в дирамах."""
from decimal import Decimal

from sqlalchemy import BigInteger, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, CreatedAtMixin
from app.modules.stock.models import Product

# Разделы меню в порядке показа
SECTIONS = ("combo", "plov", "shashlik", "soups", "hot", "salads", "bakery", "tea", "drinks", "sweets", "other")
COMBO = "combo"
PORTION = "portion"  # рецепт на 1 порцию
KAZAN = "kazan"  # рецепт на казан: всего положили / сколько порций вышло
NOT_KITCHEN_SECTIONS = ("tea", "drinks")  # новые блюда этих разделов по умолчанию не идут на кухню


class Dish(CreatedAtMixin, Base):
    __tablename__ = "dishes"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    name_ru: Mapped[str] = mapped_column(String(80))
    name_tj: Mapped[str] = mapped_column(String(80))
    section: Mapped[str] = mapped_column(String(20))
    price: Mapped[int] = mapped_column(BigInteger)  # цена порции, дирамы
    half_price: Mapped[int | None] = mapped_column(BigInteger)  # пусто — половину не продаём
    recipe_mode: Mapped[str] = mapped_column(String(10), default=PORTION)
    kazan_portions: Mapped[int | None] = mapped_column()  # «Сколько порций вышло из казана»
    # Продукты списывает повар, когда закладывает казан (раздел «Казан»), а не каждая продажа
    cook_writeoff: Mapped[bool] = mapped_column(default=False, server_default="false")
    # Готовит кухня: блюдо попадает на экран повара. Чай и напитки — обычно нет.
    to_kitchen: Mapped[bool] = mapped_column(default=True, server_default="true")
    is_active: Mapped[bool] = mapped_column(default=True)

    recipe: Mapped[list["RecipeItem"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="RecipeItem.id")
    combo_items: Mapped[list["ComboItem"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="ComboItem.id", foreign_keys="ComboItem.combo_id")


class RecipeItem(Base):
    """Продукт в рецепте. qty — как ввели: на 1 порцию или на весь казан (смотря recipe_mode блюда)."""

    __tablename__ = "recipe_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    dish_id: Mapped[int] = mapped_column(ForeignKey("dishes.id", ondelete="CASCADE"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    qty: Mapped[Decimal] = mapped_column(Numeric(14, 3))

    product: Mapped[Product] = relationship(lazy="joined")


class ComboItem(Base):
    """Блюдо внутри комбо (например, в бизнес-ланче: плов ×1, шакароб ×1, чайник ×1)."""

    __tablename__ = "combo_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    combo_id: Mapped[int] = mapped_column(ForeignKey("dishes.id", ondelete="CASCADE"), index=True)
    dish_id: Mapped[int] = mapped_column(ForeignKey("dishes.id"), index=True)
    qty: Mapped[int] = mapped_column()

    dish: Mapped[Dish] = relationship(lazy="joined", foreign_keys=[dish_id])
