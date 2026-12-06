"""Продажа: чек, списание со склада по рецептам, выручка в «Деньги», себестоимость на момент продажи.
Всё сохраняется одним действием — целиком или никак. Если продукта не хватило, продажа всё равно проходит:
списывается сколько есть, а сайт показывает «На складе не хватило: …»."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from app.modules.journal.actions import log_action
from app.common.errors import AppError
from app.common.numbers import round_dirams
from app.core.business_dates import can_touch_day, today_for
from app.core.dependencies import has_permission
from app.modules.categories.models import CODE_HALL_REVENUE
from app.modules.categories.repository import CategoryRepository
from app.modules.guests.repository import GuestRepository
from app.modules.guests.service import lines_text
from app.modules.loyalty import service as loyalty
from app.modules.menu.models import COMBO
from app.modules.menu.repository import DishRepository
from app.modules.menu.service import usage_per_portion
from app.modules.money.models import Transaction
from app.modules.money.repository import TransactionRepository
from app.modules.sales.models import CREDIT, PAID, STAFF, Sale, SaleLine
from app.modules.sales.repository import SaleRepository
from app.modules.sales.schemas import (
    LineOut, SaleCreate, SaleCreatedOut, SaleDetailOut, SaleOut, Shortage, WrittenOff,
)
from app.modules.kazan import service as kazan
from app.modules.kitchen import service as kitchen
from app.modules.stock.models import SALE, StockMove
from app.modules.stock.repository import ProductRepository, StockMoveRepository
from app.modules.users.models import User

THOUSANDTH = Decimal("0.001")
HALF = Decimal("0.5")


def sees_all(user: User) -> bool:
    return has_permission(user, "money.view_all")


def _can_delete(actor: User, sale: Sale) -> bool:
    return (has_permission(actor, "money.delete") and can_touch_day(actor, sale.date)
            and (sees_all(actor) or sale.author_id == actor.id))


def _out(actor: User, sale: Sale) -> SaleOut:
    return SaleOut(
        id=sale.id, date=sale.date, created_at=sale.created_at, kind=sale.kind, method=sale.method,
        guest_id=sale.guest_id, guest_name=sale.guest.name if sale.guest else None, guests_count=sale.guests_count,
        comment=sale.comment, total=sale.total, discount=sale.discount, discount_reason=sale.discount_reason,
        cost=sale.cost if has_permission(actor, "stock.prices") else None,
        author_name=sale.author.name,
        lines=[LineOut(dish_id=line.dish_id, name_ru=line.name_ru, name_tj=line.name_tj, half=line.half, qty=line.qty,
                       unit_price=line.unit_price, line_total=line.line_total) for line in sale.lines],
        can_delete=_can_delete(actor, sale),
    )


def _money_comment(sale: Sale) -> str:
    """Запись в «Деньгах»: скидка и комментарий кассира — первыми, чтобы их было видно в списке."""
    parts = []
    if sale.discount:
        parts.append(f"скидка {sale.discount / 100:g} сом.: {sale.discount_reason}")
    if sale.comment:
        parts.append(sale.comment)
    parts.append(f"Продажа: {lines_text(sale)}")
    return " · ".join(parts)[:200]


def create_sale(db: Session, actor: User, data: SaleCreate, before_commit=None, to_kitchen: bool = True) -> SaleCreatedOut:
    """before_commit(sale) — для закрытия счёта стола: отметить счёт закрытым в том же действии.
    to_kitchen=False — блюда уже ушли на кухню раньше (счёт стола)."""
    dishes = DishRepository(db)

    # 1. Строки чека: одинаковые блюда (и половинки) складываем; цены — только из меню.
    merged: dict[tuple[int, bool], int] = defaultdict(int)
    for line in data.lines:
        merged[(line.dish_id, line.half)] += line.qty
    sale_lines: list[SaleLine] = []
    need: dict[int, Decimal] = defaultdict(Decimal)  # сколько каждого продукта списать
    products = {}
    kitchen_lines: list[kitchen.Line] = []
    for (dish_id, half), qty in merged.items():
        dish = dishes.get(actor.tenant_id, dish_id)
        if not dish or not dish.is_active:
            raise AppError(422, "dish_invalid")
        if half and (dish.half_price is None or dish.section == COMBO):
            raise AppError(422, "half_not_allowed")
        kitchen_lines.append(kitchen.Line(dish=dish, half=half, qty=qty))
        portions = Decimal(qty) * (HALF if half else 1)  # ½ порции списывает половину рецепта
        line_cost = Decimal(0)
        line_cost += kazan.cost_per_portion(db, dish) * portions  # блюда «из казана»: себестоимость казана
        for product, per in usage_per_portion(dish, for_sale=True).values():
            need[product.id] += per * portions
            products[product.id] = product
            if product.last_price is not None:
                line_cost += per * portions * product.last_price
        unit_price = dish.half_price if half else dish.price
        sale_lines.append(SaleLine(dish_id=dish.id, name_ru=dish.name_ru, name_tj=dish.name_tj, half=half, qty=qty,
                                   unit_price=unit_price, line_total=unit_price * qty, cost=round_dirams(line_cost)))

    # 2. Как заплатили
    guest = None
    if data.kind == CREDIT:
        if not has_permission(actor, "guest_debts"):
            raise AppError(403, "forbidden")
        guest = GuestRepository(db).get(actor.tenant_id, data.guest_id)
        if not guest or not guest.is_active:
            raise AppError(422, "guest_invalid")

    today = today_for(actor)
    menu_total = sum(line.line_total for line in sale_lines)
    # Взяли меньше, чем по меню — скидка с причиной; взяли больше (сдача) — это не скидка
    discount, reason = 0, ""
    if data.kind == PAID and data.received is not None and data.received < menu_total:
        reason = data.discount_reason.strip()
        if not reason:
            raise AppError(422, "discount_reason_required")
        discount = menu_total - data.received
    total = menu_total - discount
    sale = SaleRepository(db).add(Sale(
        tenant_id=actor.tenant_id, date=today, author_id=actor.id, kind=data.kind,
        method=data.method if data.kind == PAID else None, guest_id=guest.id if guest else None,
        guests_count=data.guests_count, comment=data.comment.strip(), total=total,
        discount=discount, discount_reason=reason,
        cost=sum(line.cost for line in sale_lines), lines=sale_lines,
    ))

    # 3. Склад: списываем по рецептам. Строки товаров блокируем по порядку — без взаимных ожиданий.
    moves = StockMoveRepository(db)
    product_repo = ProductRepository(db)
    shortage: list[Shortage] = []
    for product_id in sorted(need):
        needed = need[product_id].quantize(THOUSANDTH, rounding=ROUND_HALF_UP)
        if needed <= 0:
            continue
        product_repo.get(actor.tenant_id, product_id, lock=True)
        remaining = moves.remaining(product_id)
        written = min(needed, max(remaining, Decimal(0)))
        if written > 0:
            moves.add(StockMove(tenant_id=actor.tenant_id, product_id=product_id, type=SALE, qty=written,
                                date=today, author_id=actor.id, sale_id=sale.id))
        if written < needed:
            p = products[product_id]
            shortage.append(Shortage(name_ru=p.name_ru, name_tj=p.name_tj, unit=p.unit,
                                     needed=float(needed), written=float(written)))

    # 4. Деньги: выручка только у «оплатили сразу». В долг — когда гость заплатит. Обед персонала — без денег.
    if data.kind == PAID and total > 0:
        category = CategoryRepository(db).get_by_code(actor.tenant_id, CODE_HALL_REVENUE)
        transaction = TransactionRepository(db).add(Transaction(
            tenant_id=actor.tenant_id, type="income", amount=total, category_id=category.id, method=data.method,
            date=today, author_id=actor.id, comment=_money_comment(sale),
        ))
        sale.transaction_id = transaction.id

    # 5. Кухня: заказ для повара (только блюда, которые готовит кухня)
    if to_kitchen:
        kitchen.add_ticket(db, actor.tenant_id, "", "staff" if data.kind == STAFF else "cashier", kitchen_lines,
                           author_id=actor.id, note=data.comment.strip(), sale_id=sale.id)

    # 6. Карта гостя: штампы за блюда из её списка
    stamps = loyalty.stamp_for_sale(db, actor, data.card_id, sale) if data.card_id else None

    log_action(db, actor, "staff_lunch" if data.kind == STAFF else "sale_create", {
        "kind": data.kind, "lines_ru": lines_text(sale), "lines_tj": lines_text(sale, "tj"), "total": total,
        "method": sale.method, "guest": guest.name if guest else None,
        "card": stamps.name if stamps else None, "stamps": stamps.added if stamps else None,
        "discount": discount or None, "discount_reason": reason or None,
    }, change=False)
    if before_commit:
        before_commit(sale)
    db.commit()
    db.refresh(sale)
    return SaleCreatedOut(sale=_out(actor, sale), shortage=shortage, loyalty=stamps)


def list_sales(db: Session, actor: User, date_from: date, date_to: date) -> list[SaleOut]:
    """Без права «Видеть все» — только свои продажи («Мои продажи сегодня»)."""
    author_id = None if sees_all(actor) else actor.id
    return [_out(actor, s) for s in SaleRepository(db).list(actor.tenant_id, date_from, date_to, author_id)]


def _get_visible(db: Session, actor: User, sale_id: int) -> Sale:
    sale = SaleRepository(db).get(actor.tenant_id, sale_id)
    if not sale or not (sees_all(actor) or sale.author_id == actor.id):
        raise AppError(404, "not_found")
    return sale


def sale_detail(db: Session, actor: User, sale_id: int) -> SaleDetailOut:
    sale = _get_visible(db, actor, sale_id)
    written = [
        WrittenOff(product_id=m.product_id, name_ru=m.product.name_ru, name_tj=m.product.name_tj,
                   unit=m.product.unit, qty=float(m.qty))
        for m in SaleRepository(db).moves(sale.id)
    ]
    return SaleDetailOut(**_out(actor, sale).model_dump(), written_off=written)


def delete_sale(db: Session, actor: User, sale_id: int) -> None:
    """Удаление продажи возвращает всё: выручка уходит из кассы, продукты — на склад, долг гостя — исчезает."""
    repo = SaleRepository(db)
    sale = _get_visible(db, actor, sale_id)
    if not can_touch_day(actor, sale.date):
        raise AppError(403, "backdate_forbidden")
    moves = StockMoveRepository(db)
    for move in repo.moves(sale.id):
        moves.delete(move)
    loyalty.unstamp_for_sale(db, actor.tenant_id, sale.id)
    transaction_id = sale.transaction_id
    log_action(db, actor, "sale_delete", {
        "kind": sale.kind, "lines_ru": lines_text(sale), "lines_tj": lines_text(sale, "tj"), "total": sale.total,
        "author": sale.author.name,
    })
    repo.delete(sale)
    db.flush()
    if transaction_id:
        money = TransactionRepository(db)
        money.delete(money.get(actor.tenant_id, transaction_id))
    db.commit()



def popular_dishes(db: Session, actor: User, days: int = 14, limit: int = 40) -> list[int]:
    """id блюд, отсортированные по проданным порциям за последние дни (без обедов персонала)."""
    from sqlalchemy import func, select

    since = today_for(actor) - timedelta(days=days)
    rows = db.execute(
        select(SaleLine.dish_id, func.sum(SaleLine.qty).label("n"))
        .join(Sale, Sale.id == SaleLine.sale_id)
        .where(Sale.tenant_id == actor.tenant_id, Sale.date >= since, Sale.kind != STAFF)
        .group_by(SaleLine.dish_id).order_by(func.sum(SaleLine.qty).desc()).limit(limit)
    ).all()
    return [r[0] for r in rows]
