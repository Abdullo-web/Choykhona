"""Правила склада: товары, приход / расход / списание, остатки, партии и сроки, стоимость склада."""
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.modules.journal.actions import log_action
from app.common.errors import AppError
from app.common.numbers import round_dirams
from app.common.uploads import MEDIA_TYPES, delete_photo, photo_path, save_photo
from app.core.business_dates import can_touch_day, check_date_allowed, today_for
from app.core.dependencies import has_permission
from app.modules.categories.models import CODE_PURCHASE
from app.modules.categories.repository import CategoryRepository
from app.modules.menu.repository import DishRepository
from app.modules.money.models import Transaction
from app.modules.money.repository import TransactionRepository
from app.modules.stock.models import COOK, IN, SALE, Product, StockMove
from app.modules.sales.repository import SaleRepository
from app.modules.stock.repository import ProductRepository, StockMoveRepository
from app.modules.stock.schemas import (
    Batch, DishUse, ExpiringBatch, KazanItemMove, KazanMove, MoveCreate, MoveOut, MovesOut, ProductCreate,
    ProductDetailOut, ProductOut, ProductUpdate, SalesDay, SalesDayProduct, StockOverviewOut,
)
from app.modules.suppliers.repository import SupplierRepository
from app.modules.users.models import User

UNIT_RU = {"kg": "кг", "g": "г", "l": "л", "pcs": "шт", "pack": "пачка", "box": "коробка", "sack": "мешок"}


def sees_prices(user: User) -> bool:
    return has_permission(user, "stock.prices")


# ---------- Товары ----------

def _product_out(p: Product, remaining: Decimal, prices: bool) -> ProductOut:
    value = round_dirams(remaining * p.last_price) if prices and p.last_price is not None else None
    return ProductOut(
        id=p.id, name_ru=p.name_ru, name_tj=p.name_tj, unit=p.unit, min_qty=float(p.min_qty),
        shelf_days=p.shelf_days, is_active=p.is_active, remaining=float(remaining),
        low=p.min_qty > 0 and remaining <= p.min_qty,
        last_price=p.last_price if prices else None, value=value,
    )


def overview(db: Session, actor: User, include_hidden: bool) -> StockOverviewOut:
    """Остатки всех товаров и стоимость склада = Σ(остаток × последняя цена)."""
    show_hidden = include_hidden and has_permission(actor, "products.edit")
    remaining = StockMoveRepository(db).remaining_all(actor.tenant_id)
    prices = sees_prices(actor)
    products = [
        _product_out(p, remaining.get(p.id, Decimal(0)), prices)
        for p in ProductRepository(db).list(actor.tenant_id, show_hidden)
    ]
    stock_value = sum(p.value or 0 for p in products if p.is_active) if prices else None
    return StockOverviewOut(products=products, stock_value=stock_value)


def _get_product(db: Session, actor: User, product_id: int, lock: bool = False) -> Product:
    product = ProductRepository(db).get(actor.tenant_id, product_id, lock=lock)
    if not product:
        raise AppError(404, "not_found")
    return product


def compute_batches(incoming: list[StockMove], outgoing: Decimal, shelf_days: int | None, today: date) -> list[Batch]:
    """Партии по принципу «сначала уходит то, что купили раньше»."""
    to_consume = outgoing
    batches = []
    for move in incoming:
        taken = min(move.qty, to_consume)
        to_consume -= taken
        left = move.qty - taken
        if left > 0:
            days_left = shelf_days - (today - move.date).days if shelf_days else None
            batches.append(Batch(date=move.date, qty_left=float(left), days_left=days_left))
    return batches


def expiring(db: Session, actor: User) -> list[ExpiringBatch]:
    """Партии, которые испортятся сегодня или завтра, или уже просрочены (для Главной)."""
    moves = StockMoveRepository(db)
    today = today_for(actor)
    result = []
    for product in ProductRepository(db).list(actor.tenant_id, include_hidden=False):
        if not product.shelf_days:
            continue
        for b in compute_batches(moves.incoming(product.id), moves.outgoing_total(product.id), product.shelf_days, today):
            if b.days_left is not None and b.days_left <= 1:
                result.append(ExpiringBatch(
                    product_id=product.id, name_ru=product.name_ru, name_tj=product.name_tj, unit=product.unit,
                    qty_left=b.qty_left, bought_days_ago=(today - b.date).days, days_left=b.days_left,
                ))
    return sorted(result, key=lambda x: (x.days_left, x.name_ru))


def product_detail(db: Session, actor: User, product_id: int) -> ProductDetailOut:
    product = _get_product(db, actor, product_id)
    moves = StockMoveRepository(db)
    today = today_for(actor)
    batches = compute_batches(moves.incoming(product.id), moves.outgoing_total(product.id), product.shelf_days, today)
    return ProductDetailOut(
        product=_product_out(product, moves.remaining(product.id), sees_prices(actor)),
        batches=batches,
        history=[_move_out(actor, m) for m in moves.history(product.id)],
    )


def create_product(db: Session, actor: User, data: ProductCreate) -> ProductOut:
    product = ProductRepository(db).add(Product(tenant_id=actor.tenant_id, **data.model_dump()))
    log_action(db, actor, "product_create", {"name_ru": product.name_ru, "name_tj": product.name_tj, "unit": product.unit})
    db.commit()
    return _product_out(product, Decimal(0), sees_prices(actor))


def update_product(db: Session, actor: User, product_id: int, data: ProductUpdate) -> ProductOut:
    product = _get_product(db, actor, product_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        if value is None and field != "shelf_days":
            continue
        setattr(product, field, value)
    log_action(db, actor, "product_update", {"name_ru": product.name_ru, "name_tj": product.name_tj,
                                              "fields": sorted(data.model_dump(exclude_unset=True))})
    db.commit()
    return _product_out(product, StockMoveRepository(db).remaining(product.id), sees_prices(actor))


def delete_product(db: Session, actor: User, product_id: int) -> str:
    """Товар с историей или из рецептов не стирается, а скрывается. Возвращает «hidden» или «deleted»."""
    product = _get_product(db, actor, product_id)
    if StockMoveRepository(db).has_moves(product.id) or DishRepository(db).product_in_recipes(product.id):
        product.is_active = False
        result = "hidden"
    else:
        ProductRepository(db).delete(product)
        result = "deleted"
    log_action(db, actor, "product_delete", {"name_ru": product.name_ru, "name_tj": product.name_tj, "result": result})
    db.commit()
    return result


# ---------- Движения ----------

def _can_delete_move(actor: User, move: StockMove) -> bool:
    return move.type not in (SALE, COOK) and has_permission(actor, "stock.delete") and can_touch_day(actor, move.date)


def _move_out(actor: User, m: StockMove) -> MoveOut:
    prices = sees_prices(actor)
    return MoveOut(
        id=m.id, type=m.type, product_id=m.product_id, product_ru=m.product.name_ru, product_tj=m.product.name_tj,
        unit=m.product.unit, qty=float(m.qty), unit_price=m.unit_price if prices else None,
        total=m.total if prices else None, date=m.date, created_at=m.created_at, author_name=m.author.name,
        comment=m.comment, paid=m.transaction_id is not None, has_photo=m.photo is not None,
        supplier_id=m.supplier_id, supplier_name=m.supplier.name if m.supplier else None,
        paid_now=m.paid_amount if prices and m.supplier_id else None,
        can_delete=_can_delete_move(actor, m),
    )


def list_moves(db: Session, actor: User, date_from: date, date_to: date, type_: str | None) -> MovesOut:
    """Приходы, расходы и списания по одному; продажи — одной строкой на день (продукт за день + на какие блюда);
    казаны — одной строкой на казан."""
    if date_from > date_to:
        raise AppError(422, "validation_error")
    repo = StockMoveRepository(db)
    moves = [] if type_ in (SALE, COOK) else [_move_out(actor, m) for m in repo.list(actor.tenant_id, date_from, date_to, type_)]
    sales_days: list[SalesDay] = []
    kazans: list[KazanMove] = []
    if type_ in (None, SALE):
        products = {p.id: p for p in ProductRepository(db).list(actor.tenant_id, include_hidden=True)}
        uses = _dish_uses(db, actor.tenant_id, date_from, date_to)
        days: dict[date, SalesDay] = {}
        counts = SaleRepository(db).count_by_day(actor.tenant_id, date_from, date_to)
        for day, product_id, qty, _ in repo.sales_by_day(actor.tenant_id, date_from, date_to):
            p = products[product_id]
            entry = days.setdefault(day, SalesDay(date=day, sales_count=counts.get(day, 0), products=[]))
            dishes = sorted(uses.get((day, product_id), []), key=lambda u: -u.qty)
            entry.products.append(SalesDayProduct(product_id=p.id, name_ru=p.name_ru, name_tj=p.name_tj,
                                                  unit=p.unit, qty=float(qty), dishes=dishes))
        for entry in days.values():
            entry.products.sort(key=lambda x: x.name_ru)
        sales_days = sorted(days.values(), key=lambda d: d.date, reverse=True)
    if type_ in (None, SALE, COOK):
        from app.modules.kazan.models import KazanBatch  # здесь, чтобы не было круговой зависимости модулей

        rows = db.scalars(select(KazanBatch).where(KazanBatch.tenant_id == actor.tenant_id, KazanBatch.date >= date_from,
                                                   KazanBatch.date <= date_to).order_by(KazanBatch.id.desc()))
        kazans = [KazanMove(id=k.id, date=k.date, created_at=k.created_at, dish_ru=k.dish.name_ru, dish_tj=k.dish.name_tj,
                            portions=k.portions, author_name=k.author.name,
                            items=[KazanItemMove(product_id=i.product_id, name_ru=i.product.name_ru,
                                                 name_tj=i.product.name_tj, unit=i.product.unit, qty=float(i.qty))
                                   for i in sorted(k.items, key=lambda i: -i.qty)])
                  for k in rows]
    return MovesOut(moves=moves, sales_days=sales_days, kazans=kazans)


def _dish_uses(db: Session, tenant_id: int, date_from: date, date_to: date) -> dict:
    """{(день, товар): [DishUse]} — на какие блюда ушёл продукт по рецептам (½ порции — половина)."""
    from app.modules.menu.repository import DishRepository
    from app.modules.menu.service import usage_per_portion
    from app.modules.sales.models import Sale, SaleLine

    portions = case((SaleLine.half.is_(True), SaleLine.qty * 0.5), else_=SaleLine.qty)
    rows = db.execute(
        select(Sale.date, SaleLine.dish_id, func.sum(portions))
        .join(Sale, Sale.id == SaleLine.sale_id)
        .where(Sale.tenant_id == tenant_id, Sale.date >= date_from, Sale.date <= date_to)
        .group_by(Sale.date, SaleLine.dish_id)
    ).all()
    dishes = {d.id: d for d in DishRepository(db).list(tenant_id, include_hidden=True)}
    usage_cache: dict[int, dict] = {}
    result: dict = defaultdict(list)
    for day, dish_id, n in rows:
        dish = dishes.get(dish_id)
        if not dish:
            continue
        usage = usage_cache.setdefault(dish_id, usage_per_portion(dish, for_sale=True))
        for product, per in usage.values():
            result[(day, product.id)].append(DishUse(name_ru=dish.name_ru, name_tj=dish.name_tj, portions=float(n),
                                                     qty=float(round(per * Decimal(str(n)), 3))))
    return result


def _format_qty(qty: Decimal) -> str:
    return format(qty.normalize(), "f").replace(".", ",")


def _paid_now(db: Session, actor: User, data: MoveCreate, total: int) -> int:
    """Сколько отдали за приход сейчас (это уйдёт в расходы). Остальное — долг поставщику."""
    if data.supplier_id is None:
        return total if data.paid_from_cash else 0
    supplier = SupplierRepository(db).get(actor.tenant_id, data.supplier_id)
    if not supplier or not supplier.is_active:
        raise AppError(422, "supplier_invalid")
    if data.pay_mode == "now":
        return total
    if data.pay_mode == "debt":
        return 0
    if data.paid_now is None or data.paid_now > total:
        raise AppError(422, "paid_now_invalid")
    return data.paid_now


def create_move(db: Session, actor: User, data: MoveCreate) -> MoveOut:
    """Приход, расход или списание. Всё сохраняется целиком или не сохраняется вовсе."""
    moves = StockMoveRepository(db)
    product = _get_product(db, actor, data.product_id, lock=True)
    if not product.is_active:
        raise AppError(422, "product_hidden")
    day = data.date or today_for(actor)
    check_date_allowed(actor, day)
    move = StockMove(tenant_id=actor.tenant_id, product_id=product.id, type=data.type, qty=data.qty, date=day,
                     comment=data.comment.strip(), author_id=actor.id)

    if data.type == IN:
        if data.unit_price is None:
            raise AppError(422, "price_required")
        move.unit_price = data.unit_price
        move.total = round_dirams(data.qty * data.unit_price)
        move.paid_amount = _paid_now(db, actor, data, move.total)
        move.supplier_id = data.supplier_id
        if move.paid_amount > 0:
            category = CategoryRepository(db).get_by_code(actor.tenant_id, CODE_PURCHASE)
            note = f"{product.name_ru} {_format_qty(data.qty)} {UNIT_RU[product.unit]}"
            if data.supplier_id:
                note += f" · {SupplierRepository(db).get(actor.tenant_id, data.supplier_id).name}"
            transaction = TransactionRepository(db).add(Transaction(
                tenant_id=actor.tenant_id, type="expense", amount=move.paid_amount, category_id=category.id,
                method=data.method, date=day, author_id=actor.id,
                comment=f"{note} · {move.comment}" if move.comment else note,
            ))
            move.transaction_id = transaction.id
    elif data.qty > moves.remaining(product.id):
        raise AppError(409, "insufficient_stock", remaining=float(moves.remaining(product.id)))

    saved_photo = save_photo(actor.tenant_id, data.photo) if data.photo and data.type == IN else None
    try:
        move.photo = saved_photo
        moves.add(move)
        if data.type == IN:
            product.last_price = moves.latest_price(product.id)  # запоминаем последнюю цену закупки
        supplier_name = move.supplier.name if move.supplier_id and move.supplier else None
        if move.supplier_id and not supplier_name:
            supplier_name = SupplierRepository(db).get(actor.tenant_id, move.supplier_id).name
        log_action(db, actor, "stock_move_create", {
            "type": move.type, "product_ru": product.name_ru, "product_tj": product.name_tj, "unit": product.unit,
            "qty": _format_qty(move.qty), "total": move.total, "supplier": supplier_name,
            "debt": (move.total - move.paid_amount) if move.supplier_id else None, "comment": move.comment,
        })
        db.commit()
    except Exception:
        delete_photo(saved_photo)  # не оставляем фото без записи
        raise
    db.refresh(move)
    return _move_out(actor, move)


def delete_move(db: Session, actor: User, move_id: int) -> None:
    """Удаление движения. У прихода вместе с ним удаляются расход «Закупка продуктов» и фото чека."""
    moves = StockMoveRepository(db)
    move = moves.get(actor.tenant_id, move_id)
    if not move:
        raise AppError(404, "not_found")
    if move.type == SALE:
        raise AppError(409, "sale_move")  # удаляется только вместе с продажей
    if move.type == COOK:
        raise AppError(409, "kazan_move")  # удаляется только вместе с казаном
    if not can_touch_day(actor, move.date):
        raise AppError(403, "backdate_forbidden")
    product = _get_product(db, actor, move.product_id, lock=True)
    if move.type == IN and moves.remaining(product.id) - move.qty < 0:
        raise AppError(409, "stock_would_be_negative")
    photo = move.photo
    transaction_id = move.transaction_id
    log_action(db, actor, "stock_move_delete", {
        "type": move.type, "product_ru": product.name_ru, "product_tj": product.name_tj, "unit": product.unit,
        "qty": _format_qty(move.qty), "total": move.total, "author": move.author.name,
    })
    moves.delete(move)
    db.flush()
    if transaction_id:
        money = TransactionRepository(db)
        money.delete(money.get(actor.tenant_id, transaction_id))
    if move.type == IN:
        product.last_price = moves.latest_price(product.id) or product.last_price
    db.commit()
    delete_photo(photo)


def move_photo(db: Session, actor: User, move_id: int) -> tuple[Path, str]:
    move = StockMoveRepository(db).get(actor.tenant_id, move_id)
    if not move or not move.photo:
        raise AppError(404, "not_found")
    path = photo_path(move.photo)
    if not path.exists():
        raise AppError(404, "not_found")
    return path, MEDIA_TYPES[path.suffix]
