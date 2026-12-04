"""Казан: закладка (списание продуктов сразу), калькулятор на порцию, продано из казана, удаление по ошибке."""
from collections import defaultdict
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.common.numbers import round_dirams
from app.core.business_dates import can_touch_day, today_for
from app.core.dependencies import has_permission
from app.modules.journal.actions import log_action
from app.modules.kazan.models import KazanBatch, KazanItem
from app.modules.kazan.schemas import DishPrefill, KazanCreatedOut, KazanIn, KazanItemOut, KazanOut, ModeIn
from app.modules.menu.models import COMBO, KAZAN, Dish
from app.modules.menu.repository import DishRepository
from app.modules.menu.service import per_portion
from app.modules.sales.models import Sale, SaleLine
from app.modules.sales.schemas import Shortage
from app.modules.stock.models import COOK, Product, StockMove
from app.modules.stock.repository import ProductRepository, StockMoveRepository
from app.modules.users.models import User

THOUSANDTH = Decimal("0.001")
DEFAULT_PORTIONS = 10


def _sees_prices(user: User) -> bool:
    return has_permission(user, "stock.prices")


def _moves(db: Session, kazan_id: int) -> list[StockMove]:
    return list(db.scalars(select(StockMove).where(StockMove.kazan_id == kazan_id).order_by(StockMove.id)))


def _item(p: Product, qty: Decimal, portions: int) -> KazanItemOut:
    return KazanItemOut(product_id=p.id, name_ru=p.name_ru, name_tj=p.name_tj, unit=p.unit, qty=float(qty),
                        per_portion=float((qty / portions).quantize(THOUSANDTH, rounding=ROUND_HALF_UP)))


def _sold(db: Session, k: KazanBatch) -> float:
    """Порций продано после закладки — до следующего казана этого блюда (½ = 0,5)."""
    nxt = db.scalar(select(func.min(KazanBatch.created_at)).where(
        KazanBatch.tenant_id == k.tenant_id, KazanBatch.dish_id == k.dish_id, KazanBatch.created_at > k.created_at))
    rows = db.execute(
        select(SaleLine.qty, SaleLine.half).join(Sale, Sale.id == SaleLine.sale_id)
        .where(Sale.tenant_id == k.tenant_id, SaleLine.dish_id == k.dish_id, Sale.created_at >= k.created_at,
               *([Sale.created_at < nxt] if nxt else []))
    ).all()
    return float(sum(Decimal(q) * (Decimal("0.5") if half else 1) for q, half in rows))


def _out(db: Session, actor: User, k: KazanBatch) -> KazanOut:
    prices = _sees_prices(actor)
    items = [_item(i.product, i.qty, k.portions) for i in k.items]
    return KazanOut(
        id=k.id, dish_id=k.dish_id, dish_ru=k.dish.name_ru, dish_tj=k.dish.name_tj, date=k.date, created_at=k.created_at,
        author_name=k.author.name, portions=k.portions, sold=_sold(db, k), items=items,
        cost=k.cost if prices else None, cost_per_portion=round(k.cost / k.portions) if prices else None,
        price=k.dish.price,
        can_delete=has_permission(actor, "stock.delete") and can_touch_day(actor, k.date),
    )


def cost_per_portion(db: Session, dish: Dish) -> Decimal:
    """Себестоимость порции из последнего казана (для блюд, где продукты списывает повар). Комбо — по частям."""
    if dish.section == COMBO:
        return sum((cost_per_portion(db, part.dish) * part.qty for part in dish.combo_items), Decimal(0))
    if not dish.cook_writeoff:
        return Decimal(0)
    last = db.scalar(select(KazanBatch).where(KazanBatch.dish_id == dish.id).order_by(KazanBatch.id.desc()).limit(1))
    if last:
        return Decimal(last.cost) / last.portions
    # Казана ещё не было — оценка по рецепту
    return sum((per_portion(dish, i) * i.product.last_price for i in dish.recipe if i.product.last_price),
               Decimal(0))


def dishes(db: Session, actor: User) -> list[DishPrefill]:
    """Блюда для калькулятора. Рецепт «на казан» — как есть; «на порцию» — на 10 порций для начала."""
    result = []
    for d in DishRepository(db).list(actor.tenant_id, include_hidden=False):
        if d.section == COMBO:
            continue
        portions = d.kazan_portions if d.recipe_mode == KAZAN and d.kazan_portions else DEFAULT_PORTIONS
        items = [_item(i.product, i.qty if d.recipe_mode == KAZAN else i.qty * portions, portions) for i in d.recipe]
        result.append(DishPrefill(id=d.id, name_ru=d.name_ru, name_tj=d.name_tj, price=d.price,
                                  cook_writeoff=d.cook_writeoff, portions=portions, items=items))
    return result


def list_kazans(db: Session, actor: User, days: int = 7) -> list[KazanOut]:
    since = today_for(actor) - timedelta(days=days - 1)
    rows = db.scalars(select(KazanBatch).where(KazanBatch.tenant_id == actor.tenant_id, KazanBatch.date >= since)
                      .order_by(KazanBatch.id.desc()).limit(100))
    return [_out(db, actor, k) for k in rows]


def create_kazan(db: Session, actor: User, data: KazanIn) -> KazanCreatedOut:
    dish = DishRepository(db).get(actor.tenant_id, data.dish_id)
    if not dish or not dish.is_active or dish.section == COMBO:
        raise AppError(422, "dish_invalid")
    merged: dict[int, Decimal] = defaultdict(Decimal)
    for item in data.items:
        merged[item.product_id] += item.qty
    products = ProductRepository(db)
    moves = StockMoveRepository(db)
    today = today_for(actor)
    k = KazanBatch(tenant_id=actor.tenant_id, dish_id=dish.id, date=today, author_id=actor.id,
                   portions=data.portions, comment=data.comment.strip())
    db.add(k)
    db.flush()
    cost = Decimal(0)
    shortage: list[Shortage] = []
    for product_id in sorted(merged):  # блокируем товары по порядку — без взаимных ожиданий
        product = products.get(actor.tenant_id, product_id, lock=True)
        if not product:
            raise AppError(422, "product_invalid")
        needed = merged[product_id].quantize(THOUSANDTH, rounding=ROUND_HALF_UP)
        remaining = moves.remaining(product_id)
        written = min(needed, max(remaining, Decimal(0)))
        if written < needed:  # повар взял больше, чем записано на складе — списываем, что есть, и предупреждаем
            shortage.append(Shortage(name_ru=product.name_ru, name_tj=product.name_tj, unit=product.unit,
                                     needed=float(needed), written=float(written)))
        k.items.append(KazanItem(product_id=product_id, qty=needed))
        if written > 0:
            db.add(StockMove(tenant_id=actor.tenant_id, product_id=product_id, type=COOK, qty=written, date=today,
                             author_id=actor.id, kazan_id=k.id, comment=f"Казан: {dish.name_ru}"[:200]))
        if product.last_price:
            cost += needed * product.last_price
    k.cost = round_dirams(cost)
    switched = not dish.cook_writeoff
    dish.cook_writeoff = True  # дальше продажи этого блюда продукты не списывают
    log_action(db, actor, "kazan_create", {"dish_ru": dish.name_ru, "dish_tj": dish.name_tj, "portions": k.portions})
    db.commit()
    db.refresh(k)
    return KazanCreatedOut(kazan=_out(db, actor, k), shortage=shortage, switched=switched)


def delete_kazan(db: Session, actor: User, kazan_id: int) -> None:
    """Ошибка повара: казан удаляется, продукты возвращаются на склад."""
    k = db.scalar(select(KazanBatch).where(KazanBatch.id == kazan_id, KazanBatch.tenant_id == actor.tenant_id))
    if not k:
        raise AppError(404, "not_found")
    if not has_permission(actor, "stock.delete"):
        raise AppError(403, "forbidden")
    if not can_touch_day(actor, k.date):
        raise AppError(403, "backdate_forbidden")
    for m in _moves(db, k.id):
        db.delete(m)
    log_action(db, actor, "kazan_delete", {"dish_ru": k.dish.name_ru, "dish_tj": k.dish.name_tj, "portions": k.portions})
    db.delete(k)
    db.commit()


def set_mode(db: Session, actor: User, dish_id: int, data: ModeIn) -> None:
    """Вернуть «списывать продукты при каждой продаже по рецепту» (или включить «при закладке казана»)."""
    dish = DishRepository(db).get(actor.tenant_id, dish_id)
    if not dish or dish.section == COMBO:
        raise AppError(404, "not_found")
    dish.cook_writeoff = data.cook_writeoff
    log_action(db, actor, "dish_update", {"name_ru": dish.name_ru, "name_tj": dish.name_tj})
    db.commit()
