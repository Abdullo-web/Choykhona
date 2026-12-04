"""Помощник (раздел 5.7): «Купить на завтра» и советы «Как заработать больше».
Подсказки примерные: по расходу за последние 7 дней и по тому, сколько гостей обычно в этот день недели."""
import math
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.business_dates import today_for
from app.core.dependencies import has_permission
from app.modules.assistant.schemas import AssistantOut, BuyPlan, BuyRow, Tip
from app.modules.guests import service as guests
from app.modules.menu.models import COMBO
from app.modules.menu.repository import DishRepository
from app.modules.menu.service import dish_cost
from app.modules.sales.models import STAFF, Sale, SaleLine
from app.modules.stock import service as stock
from app.modules.stock.models import COOK, IN, OUT, SALE, WRITEOFF, Product, StockMove
from app.modules.stock.repository import ProductRepository, StockMoveRepository
from app.modules.suppliers import service as suppliers
from app.modules.suppliers.models import Supplier
from app.modules.users.models import User

RESERVE = Decimal("1.2")  # запас 20%
LOAD_MIN, LOAD_MAX = Decimal("0.7"), Decimal("1.6")  # от −30% до +60%
WHOLE_UNITS = {"pcs", "pack", "box", "sack"}  # штуки — до целых


def _round_up(qty: Decimal, unit: str) -> float:
    """Удобное количество: штуки — до целых, кг и литры — до 0,1 (в большую сторону)."""
    if unit in WHOLE_UNITS or unit == "g":
        return float(math.ceil(qty))
    return math.ceil(qty * 10) / 10


# ---------- Часть 1: купить на завтра ----------

def _load_factor(db: Session, tenant_id: int, today: date, tomorrow: date) -> Decimal:
    """Насколько завтра загруженнее среднего дня — по чекам за последние 4 недели."""
    start = today - timedelta(days=28)
    rows = db.execute(
        select(Sale.date, func.count())
        .where(Sale.tenant_id == tenant_id, Sale.kind != STAFF, Sale.date >= start, Sale.date < today)
        .group_by(Sale.date)
    )
    per_day = {d: c for d, c in rows}
    total = sum(per_day.values())
    if not total:
        return Decimal(1)
    average_day = Decimal(total) / 28
    same_weekday = [per_day.get(start + timedelta(days=i), 0) for i in range(28)
                    if (start + timedelta(days=i)).weekday() == tomorrow.weekday()]
    factor = Decimal(sum(same_weekday)) / len(same_weekday) / average_day
    return min(max(factor, LOAD_MIN), LOAD_MAX)


def buy_plan(db: Session, actor: User) -> BuyPlan:
    today = today_for(actor)
    tomorrow = today + timedelta(days=1)
    factor = _load_factor(db, actor.tenant_id, today, tomorrow)
    usage = dict(db.execute(
        select(StockMove.product_id, func.sum(StockMove.qty))
        .where(StockMove.tenant_id == actor.tenant_id, StockMove.type.in_((OUT, SALE, COOK)),
               StockMove.date > today - timedelta(days=7), StockMove.date <= today)
        .group_by(StockMove.product_id)
    ).all())
    remaining = StockMoveRepository(db).remaining_all(actor.tenant_id)
    prices = has_permission(actor, "stock.prices")
    rows = []
    for p in ProductRepository(db).list(actor.tenant_id, include_hidden=False):
        daily = Decimal(usage.get(p.id, 0)) / 7
        left = remaining.get(p.id, Decimal(0))
        need = daily * factor * RESERVE + p.min_qty - left
        if need <= 0:
            continue
        buy = _round_up(need, p.unit)
        approx = round(Decimal(str(buy)) * p.last_price) if prices and p.last_price is not None else None
        rows.append(BuyRow(product_id=p.id, name_ru=p.name_ru, name_tj=p.name_tj, unit=p.unit,
                           daily=round(float(daily), 3), remaining=float(left), buy=buy, approx_sum=approx))
    total = sum(r.approx_sum or 0 for r in rows) if prices else None
    return BuyPlan(tomorrow=tomorrow, load_percent=round((factor - 1) * 100), rows=rows, total=total)


# ---------- Часть 2: как заработать больше ----------

def _dish_tips(db: Session, actor: User, today: date) -> list[Tip]:
    month_ago = today - timedelta(days=29)
    sold = dict(db.execute(
        select(SaleLine.dish_id, func.sum(SaleLine.qty))
        .join(Sale, Sale.id == SaleLine.sale_id)
        .where(Sale.tenant_id == actor.tenant_id, Sale.kind != STAFF, Sale.date >= month_ago)
        .group_by(SaleLine.dish_id)
    ).all())
    raise_price, loss, offer, not_sold, no_recipe = [], [], [], [], []
    for dish in DishRepository(db).list(actor.tenant_id, include_hidden=False):
        cost, _, has_recipe = dish_cost(dish)
        name = {"name_ru": dish.name_ru, "name_tj": dish.name_tj}
        if not has_recipe:
            if dish.section != COMBO:
                no_recipe.append(name)
        elif dish.price:
            pct = (dish.price - cost) / dish.price * 100
            if cost > dish.price:
                loss.append({**name, "price": dish.price, "cost": cost})
            elif pct < 25:
                # цена, при которой прибыль ≈ 40%, округлённая вверх до целых сомони
                suggested = math.ceil(cost / 0.6 / 100) * 100
                raise_price.append({**name, "pct": round(pct), "price": dish.price, "suggested": suggested})
            elif pct >= 50 and sold.get(dish.id, 0) >= 5:
                offer.append({**name, "pct": round(pct), "sold": int(sold[dish.id])})
        created = dish.created_at.date() if dish.created_at else today
        if dish.id not in sold and created <= month_ago:
            not_sold.append(name)

    tips = []
    if raise_price:
        tips.append(Tip(kind="raise_price", data={"dishes": sorted(raise_price, key=lambda d: d["pct"])[:3]}))
    if loss:
        tips.append(Tip(kind="loss", data={"dishes": loss}))
    if offer:
        tips.append(Tip(kind="offer_more", data={"dishes": sorted(offer, key=lambda d: -d["sold"])[:2]}))
    if not_sold:
        tips.append(Tip(kind="not_sold", data={"dishes": not_sold}))
    if no_recipe:
        tips.append(Tip(kind="no_recipe", data={"dishes": no_recipe}))
    return tips


def _spoiled_tip(db: Session, actor: User, today: date) -> list[Tip]:
    rows = db.execute(
        select(Product, func.sum(StockMove.qty))
        .join(Product, Product.id == StockMove.product_id)
        .where(StockMove.tenant_id == actor.tenant_id, StockMove.type == WRITEOFF,
               StockMove.date >= today - timedelta(days=29))
        .group_by(Product.id)
    ).all()
    if not rows:
        return []
    # больше всего портится — по сумме потерь (если цены нет — по количеству)
    product, qty = max(rows, key=lambda r: (r[1] * (r[0].last_price or 0), r[1]))
    return [Tip(kind="most_spoiled", data={"name_ru": product.name_ru, "name_tj": product.name_tj,
                                           "qty": float(qty), "unit": product.unit})]


def _hour_tips(db: Session, actor: User, today: date) -> list[Tip]:
    tz = ZoneInfo(actor.tenant.timezone)
    sales = db.scalars(select(Sale).where(Sale.tenant_id == actor.tenant_id, Sale.kind != STAFF,
                                          Sale.date >= today - timedelta(days=29)))
    by_hour = defaultdict(int)
    days = set()
    for s in sales:
        by_hour[s.created_at.astimezone(tz).hour] += 1
        days.add(s.date)
    if not by_hour:
        return []
    peak = max(by_hour, key=lambda h: (by_hour[h], -h))
    tips = [Tip(kind="peak_hour", data={"hour": peak, "checks": round(by_hour[peak] / len(days))})]
    quiet = min(range(10, 21), key=lambda h: (by_hour.get(h, 0), h))
    if by_hour.get(quiet, 0) < by_hour[peak] / 3:
        tips.append(Tip(kind="quiet_hours", data={"from": quiet, "to": quiet + 1}))
    return tips


def _no_price_tip(db: Session, actor: User) -> list[Tip]:
    missing = {}
    for dish in DishRepository(db).list(actor.tenant_id, include_hidden=False):
        for item in dish.recipe:
            if item.product.last_price is None:
                missing[item.product_id] = {"name_ru": item.product.name_ru, "name_tj": item.product.name_tj}
    return [Tip(kind="no_purchase_price", data={"products": list(missing.values())})] if missing else []


def _cheaper_tip(db: Session, actor: User, today: date) -> list[Tip]:
    """Один и тот же продукт у разных поставщиков за 60 дней: последняя цена у каждого, разница ≥ 5%."""
    rows = db.execute(
        select(StockMove.product_id, Product.name_ru, Product.name_tj, Product.unit, Supplier.name, StockMove.unit_price)
        .join(Product, Product.id == StockMove.product_id)
        .join(Supplier, Supplier.id == StockMove.supplier_id)
        .where(StockMove.tenant_id == actor.tenant_id, StockMove.type == IN, StockMove.supplier_id.isnot(None),
               StockMove.date >= today - timedelta(days=59))
        .order_by(StockMove.date, StockMove.id)
    ).all()
    latest = defaultdict(dict)  # товар → {поставщик: последняя цена}
    names = {}
    for pid, ru, tj, unit, supplier, price in rows:
        latest[pid][supplier] = price
        names[pid] = (ru, tj, unit)
    found = []
    for pid, by_supplier in latest.items():
        if len(by_supplier) < 2:
            continue
        cheap = min(by_supplier, key=by_supplier.get)
        dear = max(by_supplier, key=by_supplier.get)
        if by_supplier[cheap] and (by_supplier[dear] - by_supplier[cheap]) / by_supplier[cheap] >= 0.05:
            ru, tj, unit = names[pid]
            found.append({"name_ru": ru, "name_tj": tj, "unit": unit, "cheap": cheap, "cheap_price": by_supplier[cheap],
                          "dear": dear, "dear_price": by_supplier[dear],
                          "pct": round((by_supplier[dear] - by_supplier[cheap]) / by_supplier[cheap] * 100)})
    return [Tip(kind="cheaper", data={"items": found})] if found else []


def tips(db: Session, actor: User) -> list[Tip]:
    today = today_for(actor)
    result = _dish_tips(db, actor, today)
    result += _spoiled_tip(db, actor, today)
    result += _hour_tips(db, actor, today)
    result += _no_price_tip(db, actor)
    result += _cheaper_tip(db, actor, today)
    expiring = stock.expiring(db, actor)
    if expiring:
        result.append(Tip(kind="expiring", data={"items": [e.model_dump() for e in expiring]}))
    guest_list = guests.list_guests(db, actor, False)
    if guest_list.total_debt > 0:
        top = guest_list.guests[0]
        result.append(Tip(kind="guests_owe", data={"total": guest_list.total_debt, "name": top.name, "debt": top.debt,
                                                    "since": top.debt_since.isoformat() if top.debt_since else None}))
    supplier_list = suppliers.list_suppliers(db, actor, False)
    if supplier_list.total_debt > 0:
        top = supplier_list.suppliers[0]
        result.append(Tip(kind="supplier_debts", data={"total": supplier_list.total_debt, "name": top.name, "debt": top.debt}))
    return result


def assistant(db: Session, actor: User) -> AssistantOut:
    return AssistantOut(plan=buy_plan(db, actor), tips=tips(db, actor) if has_permission(actor, "reports") else None)
