"""Правила меню: рецепт «на порцию» и «на казан», комбо, себестоимость и прибыль с порции.
Себестоимость = Σ (количество продукта на порцию × последняя цена закупки). Для комбо — сумма рецептов его блюд."""
from decimal import Decimal

from sqlalchemy.orm import Session

from app.modules.journal.actions import log_action
from app.common.errors import AppError
from app.common.numbers import round_dirams
from app.core.dependencies import has_permission
from app.modules.menu.models import COMBO, KAZAN, NOT_KITCHEN_SECTIONS, SECTIONS, ComboItem, Dish, RecipeItem
from app.modules.menu.repository import DishRepository
from app.modules.menu.schemas import ComboItemOut, DishIn, DishOut, MenuProduct, RecipeItemOut
from app.modules.sales.repository import SaleRepository
from app.modules.stock.models import Product
from app.modules.stock.repository import ProductRepository
from app.modules.users.models import User


def per_portion(dish: Dish, item: RecipeItem) -> Decimal:
    """Сколько продукта уходит на одну порцию. «На казан» — делим на число порций."""
    if dish.recipe_mode == KAZAN and dish.kazan_portions:
        return item.qty / dish.kazan_portions
    return item.qty


def usage_per_portion(dish: Dish, for_sale: bool = False) -> dict[int, tuple[Product, Decimal]]:
    """Какие продукты и сколько уходит на одну порцию блюда (комбо раскрывается в рецепты его блюд).
    for_sale — для списания при продаже: блюда «из казана» пропускаем, их продукты списал повар."""
    usage: dict[int, tuple[Product, Decimal]] = {}

    def add(product: Product, qty: Decimal) -> None:
        old = usage.get(product.id, (product, Decimal(0)))[1]
        usage[product.id] = (product, old + qty)

    if for_sale and dish.cook_writeoff:
        return usage
    if dish.section == COMBO:
        for part in dish.combo_items:
            for product, qty in usage_per_portion(part.dish, for_sale).values():
                add(product, qty * part.qty)
    else:
        for item in dish.recipe:
            add(item.product, per_portion(dish, item))
    return usage


def _cost(usage: dict[int, tuple[Product, Decimal]]) -> tuple[int, bool]:
    """Себестоимость порции в дирамах и «нет цены закупки» хотя бы у одного продукта."""
    total = Decimal(0)
    missing = False
    for product, qty in usage.values():
        if product.last_price is None:
            missing = True
        else:
            total += qty * product.last_price
    return round_dirams(total), missing


def dish_cost(dish: Dish) -> tuple[int, bool, bool]:
    """Себестоимость порции, «нет цены закупки» и «есть рецепт / состав» (для Помощника)."""
    cost, missing = _cost(usage_per_portion(dish))
    has_recipe = bool(dish.combo_items if dish.section == COMBO else dish.recipe)
    return cost, missing, has_recipe


def _out(dish: Dish, prices: bool) -> DishOut:
    is_combo = dish.section == COMBO
    usage = usage_per_portion(dish)
    cost, missing = _cost(usage)
    has_recipe = bool(dish.combo_items if is_combo else dish.recipe)
    show_cost = prices and has_recipe
    profit = dish.price - cost if show_cost else None
    return DishOut(
        id=dish.id, name_ru=dish.name_ru, name_tj=dish.name_tj, section=dish.section, price=dish.price,
        half_price=dish.half_price, recipe_mode=dish.recipe_mode, kazan_portions=dish.kazan_portions,
        to_kitchen=dish.to_kitchen, is_active=dish.is_active, is_combo=is_combo, has_recipe=has_recipe, missing_price=missing,
        cost=cost if show_cost else None, profit=profit,
        profit_pct=round(profit / dish.price * 100, 1) if show_cost and dish.price else None,
        separate_price=sum(c.dish.price * c.qty for c in dish.combo_items) if is_combo else None,
        recipe=[
            RecipeItemOut(
                product_id=r.product_id, name_ru=r.product.name_ru, name_tj=r.product.name_tj, unit=r.product.unit,
                qty=float(r.qty), per_portion=float(round(per_portion(dish, r), 4)),
                cost=round_dirams(per_portion(dish, r) * r.product.last_price)
                if prices and r.product.last_price is not None else None,
            )
            for r in dish.recipe
        ] if not is_combo else [],
        combo=[ComboItemOut(dish_id=c.dish_id, name_ru=c.dish.name_ru, name_tj=c.dish.name_tj, qty=c.qty,
                            price=c.dish.price) for c in dish.combo_items] if is_combo else [],
    )


def _sort_key(d: Dish):
    return (SECTIONS.index(d.section), d.name_ru.lower())


def list_dishes(db: Session, actor: User, include_hidden: bool) -> list[DishOut]:
    show_hidden = include_hidden and has_permission(actor, "menu")
    prices = has_permission(actor, "stock.prices")
    return [_out(d, prices) for d in sorted(DishRepository(db).list(actor.tenant_id, show_hidden), key=_sort_key)]


def _get(db: Session, actor: User, dish_id: int) -> Dish:
    dish = DishRepository(db).get(actor.tenant_id, dish_id)
    if not dish:
        raise AppError(404, "not_found")
    return dish


def get_dish(db: Session, actor: User, dish_id: int) -> DishOut:
    return _out(_get(db, actor, dish_id), has_permission(actor, "stock.prices"))


def _fill(db: Session, actor: User, dish: Dish, data: DishIn) -> None:
    """Переносит данные в блюдо и проверяет рецепт или состав комбо."""
    is_combo = data.section == COMBO
    if is_combo and dish.id and DishRepository(db).in_any_combo(dish.id):
        raise AppError(422, "nested_combo")  # блюдо уже входит в другое комбо — само комбо быть не может
    old_products = {r.product_id for r in dish.recipe}
    old_parts = {c.dish_id for c in dish.combo_items}
    dish.name_ru, dish.name_tj, dish.section, dish.price = data.name_ru, data.name_tj, data.section, data.price
    dish.half_price = data.half_price
    dish.is_active = data.is_active
    if data.to_kitchen is not None:
        dish.to_kitchen = data.to_kitchen
    elif dish.id is None:  # новое блюдо без галочки — по разделу
        dish.to_kitchen = data.section not in NOT_KITCHEN_SECTIONS
    dish.recipe_mode = "portion" if is_combo else data.recipe_mode
    dish.kazan_portions = data.kazan_portions if dish.recipe_mode == KAZAN else None

    products = ProductRepository(db)
    recipe = []
    if not is_combo:
        for item in data.recipe:
            product = products.get(actor.tenant_id, item.product_id)
            # Скрытый продукт можно оставить в старом рецепте, но нельзя добавить в новый.
            if not product or (not product.is_active and product.id not in old_products):
                raise AppError(422, "product_invalid")
            recipe.append(RecipeItem(product=product, product_id=product.id, qty=item.qty))
    combo = []
    if is_combo:
        dishes = DishRepository(db)
        for item in data.combo:
            part = dishes.get(actor.tenant_id, item.dish_id)
            if not part or part.section == COMBO or part.id == dish.id or (not part.is_active and part.id not in old_parts):
                raise AppError(422, "combo_dish_invalid")
            combo.append(ComboItem(dish=part, dish_id=part.id, qty=item.qty))
    dish.recipe = recipe
    dish.combo_items = combo


def create_dish(db: Session, actor: User, data: DishIn) -> DishOut:
    dish = Dish(tenant_id=actor.tenant_id, recipe=[], combo_items=[])
    _fill(db, actor, dish, data)
    DishRepository(db).add(dish)
    log_action(db, actor, "dish_create", {"name_ru": dish.name_ru, "name_tj": dish.name_tj, "price": dish.price})
    db.commit()
    return get_dish(db, actor, dish.id)


def update_dish(db: Session, actor: User, dish_id: int, data: DishIn) -> DishOut:
    dish = _get(db, actor, dish_id)
    _fill(db, actor, dish, data)
    log_action(db, actor, "dish_update", {"name_ru": dish.name_ru, "name_tj": dish.name_tj, "price": dish.price})
    db.commit()
    db.refresh(dish)
    return get_dish(db, actor, dish.id)


def delete_dish(db: Session, actor: User, dish_id: int) -> str:
    """Блюдо, которое входит в комбо (а с этапа 8 — и уже проданное), скрывается, а не стирается."""
    repo = DishRepository(db)
    dish = _get(db, actor, dish_id)
    if repo.in_any_combo(dish.id) or SaleRepository(db).dish_was_sold(dish.id):
        dish.is_active = False
        result = "hidden"
    else:
        repo.delete(dish)
        result = "deleted"
    log_action(db, actor, "dish_delete", {"name_ru": dish.name_ru, "name_tj": dish.name_tj, "result": result})
    db.commit()
    return result


def menu_products(db: Session, actor: User) -> list[MenuProduct]:
    prices = has_permission(actor, "stock.prices")
    return [
        MenuProduct(id=p.id, name_ru=p.name_ru, name_tj=p.name_tj, unit=p.unit,
                    last_price=p.last_price if prices else None)
        for p in ProductRepository(db).list(actor.tenant_id, include_hidden=False)
    ]

