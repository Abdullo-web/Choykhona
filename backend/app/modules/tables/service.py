"""Правила столов и счетов.
- Открыть стол → счёт; официант добавляет блюда (сразу «принято»), гость по QR — «ждёт официанта».
- «Закрыть счёт»: принятые блюда становятся обычной продажей (склад, деньги, долг гостя, карта гостя)
  одним действием; не подтверждённые заказы гостя отбрасываются.
- Отменить счёт с блюдами может только тот, кто может удалять денежные записи."""
import secrets
from collections import defaultdict
from datetime import datetime, timezone

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.core.dependencies import has_permission
from app.modules.journal.actions import log_action
from app.modules.kitchen import service as kitchen
from app.modules.menu.models import COMBO, Dish
from app.modules.menu.repository import DishRepository
from app.modules.sales import service as sales
from app.modules.sales.schemas import SaleCreate, SaleCreatedOut
from app.modules.tables.models import (
    ACCEPTED, CANCELLED, CLOSED, GUEST_ITEM, OPEN, PENDING, STAFF_ITEM, DiningTable, TableOrder, TableOrderItem,
)
from app.modules.tables.schemas import (
    CloseIn, GuestItem, GuestOrderIn, GuestTableOut, ItemOut, ItemsIn, MenuDish, OpenIn, OrderOut, QtyIn,
    QuickSetupIn, TableIn, TableOut,
)
from app.modules.tenants.models import Tenant
from app.modules.users.models import User


def _manages(user: User) -> bool:
    return has_permission(user, "menu")


def _order_out(order: TableOrder) -> OrderOut:
    accepted = [i for i in order.items if i.status == ACCEPTED]
    return OrderOut(
        id=order.id, table_id=order.table_id, table_name=order.table.name, status=order.status,
        guests_count=order.guests_count, created_at=order.created_at,
        opened_by_name=order.opener.name if order.opener else None,
        items=[ItemOut(id=i.id, dish_id=i.dish_id, name_ru=i.name_ru, name_tj=i.name_tj, half=i.half, qty=i.qty,
                       unit_price=i.unit_price, source=i.source, status=i.status, note=i.note, created_at=i.created_at)
               for i in order.items],
        total=sum(i.unit_price * i.qty for i in accepted),
        pending=sum(i.qty for i in order.items if i.status == PENDING),
    )


def _open_orders(db: Session, tenant_id: int) -> dict[int, TableOrder]:
    query = select(TableOrder).where(TableOrder.tenant_id == tenant_id, TableOrder.status == OPEN)
    return {o.table_id: o for o in db.scalars(query)}


def _table_out(actor: User, table: DiningTable, order: TableOrder | None, booking=None) -> TableOut:
    return TableOut(id=table.id, name=table.name, kind=table.kind, seats=table.seats, is_active=table.is_active,
                    qr_token=table.qr_token if _manages(actor) else None,
                    order=_order_out(order) if order else None,
                    next_reservation=booking.model_dump(mode="json") if booking else None)


# ---------- Столы ----------

def list_tables(db: Session, actor: User, include_hidden: bool) -> list[TableOut]:
    query = select(DiningTable).where(DiningTable.tenant_id == actor.tenant_id, DiningTable.is_deleted.is_(False))
    if not (include_hidden and _manages(actor)):
        query = query.where(DiningTable.is_active.is_(True))
    orders = _open_orders(db, actor.tenant_id)
    tables = db.scalars(query.order_by(DiningTable.sort, DiningTable.id))
    from app.modules.reservations.service import next_for_tables  # здесь — чтобы не было круговой зависимости

    bookings = next_for_tables(db, actor.tenant_id, datetime.now(timezone.utc))
    return [_table_out(actor, t, orders.get(t.id), bookings.get(t.id)) for t in tables]


def create_table(db: Session, actor: User, data: TableIn) -> TableOut:
    last = db.scalar(select(DiningTable.sort).where(DiningTable.tenant_id == actor.tenant_id)
                     .order_by(DiningTable.sort.desc()).limit(1)) or 0
    table = DiningTable(tenant_id=actor.tenant_id, name=data.name.strip(), kind=data.kind, seats=data.seats,
                        is_active=data.is_active, qr_token=secrets.token_urlsafe(16), sort=last + 1)
    db.add(table)
    log_action(db, actor, "table_create", {"name": table.name})
    db.commit()
    return _table_out(actor, table, None)


def quick_setup(db: Session, actor: User, data: QuickSetupIn) -> list[TableOut]:
    """«Создать столы»: Стол 1…N и Топчан 1…M одной кнопкой."""
    sort = 0
    for kind, count, label in (("table", data.tables, "Стол"), ("topchan", data.topchans, "Топчан")):
        for n in range(1, count + 1):
            sort += 1
            db.add(DiningTable(tenant_id=actor.tenant_id, name=f"{label} {n}", kind=kind, sort=sort,
                               qr_token=secrets.token_urlsafe(16)))
    log_action(db, actor, "table_create", {"name": f"{data.tables} + {data.topchans}"})
    db.commit()
    return list_tables(db, actor, include_hidden=True)


def _table(db: Session, actor: User, table_id: int) -> DiningTable:
    table = db.scalar(select(DiningTable).where(DiningTable.id == table_id, DiningTable.tenant_id == actor.tenant_id,
                                                DiningTable.is_deleted.is_(False)))
    if not table:
        raise AppError(404, "not_found")
    return table


def update_table(db: Session, actor: User, table_id: int, data: TableIn) -> TableOut:
    table = _table(db, actor, table_id)
    open_order = _open_orders(db, actor.tenant_id).get(table.id)
    if not data.is_active and open_order:
        raise AppError(422, "table_busy")
    table.name, table.kind, table.seats, table.is_active = data.name.strip(), data.kind, data.seats, data.is_active
    log_action(db, actor, "table_update", {"name": table.name, "active": table.is_active})
    db.commit()
    return _table_out(actor, table, open_order)


def delete_table(db: Session, actor: User, table_id: int) -> None:
    """Удалить стол: пропадает отовсюду, QR перестаёт работать. История заказов и чеки остаются."""
    table = _table(db, actor, table_id)
    if _open_orders(db, actor.tenant_id).get(table.id):
        raise AppError(422, "table_busy")
    table.is_deleted, table.is_active = True, False
    log_action(db, actor, "table_delete", {"name": table.name})
    db.commit()


# ---------- Счёт ----------

def _order(db: Session, actor: User, order_id: int, lock: bool = False) -> TableOrder:
    query = select(TableOrder).where(TableOrder.id == order_id, TableOrder.tenant_id == actor.tenant_id)
    if lock:
        query = query.with_for_update(of=TableOrder)
    order = db.scalar(query)
    if not order:
        raise AppError(404, "not_found")
    return order


def _open(db: Session, actor: User, order_id: int) -> TableOrder:
    order = _order(db, actor, order_id, lock=True)
    if order.status != OPEN:
        raise AppError(409, "order_closed")
    return order


def get_order(db: Session, actor: User, order_id: int) -> OrderOut:
    return _order_out(_order(db, actor, order_id))


def open_order(db: Session, actor: User, table_id: int, data: OpenIn) -> OrderOut:
    table = _table(db, actor, table_id)
    if not table.is_active:
        raise AppError(422, "table_invalid")
    db.scalar(select(DiningTable).where(DiningTable.id == table.id).with_for_update())  # два официанта сразу — один счёт
    existing = _open_orders(db, actor.tenant_id).get(table.id)
    if existing:
        return _order_out(existing)
    order = TableOrder(tenant_id=actor.tenant_id, table_id=table.id, guests_count=data.guests_count, opened_by=actor.id)
    db.add(order)
    db.commit()
    db.refresh(order)
    return _order_out(order)


def _check_dish(dish: Dish | None, half: bool) -> Dish:
    if not dish or not dish.is_active:
        raise AppError(422, "dish_invalid")
    if half and (dish.half_price is None or dish.section == COMBO):
        raise AppError(422, "half_not_allowed")
    return dish


def _add_lines(db: Session, tenant_id: int, order: TableOrder, lines, source: str, status: str,
               author: User | None, note: str = "") -> None:
    dishes = DishRepository(db)
    for line in lines:
        dish = _check_dish(dishes.get(tenant_id, line.dish_id), line.half)
        # то же блюдо, добавленное так же, складываем в одну строку
        same = next((i for i in order.items if i.dish_id == dish.id and i.half == line.half and i.source == source
                     and i.status == status and not note and not i.note), None)
        if same:
            same.qty += line.qty
            continue
        order.items.append(TableOrderItem(
            dish_id=dish.id, name_ru=dish.name_ru, name_tj=dish.name_tj, half=line.half, qty=line.qty,
            unit_price=dish.half_price if line.half else dish.price, source=source, status=status, note=note,
            added_by=author.id if author else None))


def add_items(db: Session, actor: User, order_id: int, data: ItemsIn) -> OrderOut:
    order = _open(db, actor, order_id)
    _add_lines(db, actor.tenant_id, order, data.lines, STAFF_ITEM, ACCEPTED, actor)
    dishes = DishRepository(db)
    kitchen.add_ticket(db, actor.tenant_id, order.table.name, "waiter",
                       [kitchen.Line(dish=dishes.get(actor.tenant_id, line.dish_id), half=line.half, qty=line.qty)
                        for line in data.lines],
                       author_id=actor.id, table_order_id=order.id)
    db.commit()
    db.refresh(order)
    return _order_out(order)


def set_qty(db: Session, actor: User, order_id: int, item_id: int, data: QtyIn) -> OrderOut:
    order = _open(db, actor, order_id)
    item = next((i for i in order.items if i.id == item_id), None)
    if not item:
        raise AppError(404, "not_found")
    if data.qty == 0:
        order.items.remove(item)
    else:
        item.qty = data.qty
    db.commit()
    db.refresh(order)
    return _order_out(order)


def accept(db: Session, actor: User, order_id: int) -> OrderOut:
    """Официант подтвердил заказ гостя."""
    order = _open(db, actor, order_id)
    dishes = DishRepository(db)
    lines = []
    for item in order.items:
        if item.status == PENDING:
            item.status = ACCEPTED
            item.added_by = actor.id
            dish = dishes.get(actor.tenant_id, item.dish_id)
            if dish:
                lines.append(kitchen.Line(dish=dish, half=item.half, qty=item.qty, note=item.note))
    kitchen.add_ticket(db, actor.tenant_id, order.table.name, "qr", lines, author_id=actor.id,
                       table_order_id=order.id)
    db.commit()
    db.refresh(order)
    return _order_out(order)


def close(db: Session, actor: User, order_id: int, data: CloseIn) -> SaleCreatedOut:
    order = _open(db, actor, order_id)
    merged: dict[tuple[int, bool], int] = defaultdict(int)
    for item in order.items:
        if item.status == ACCEPTED:
            merged[(item.dish_id, item.half)] += item.qty
    if not merged:
        raise AppError(422, "order_empty")
    comment = " · ".join(filter(None, [order.table.name, data.comment.strip()]))[:200]
    try:
        sale_data = SaleCreate(lines=[{"dish_id": d, "half": h, "qty": q} for (d, h), q in merged.items()],
                               kind=data.kind, method=data.method, guest_id=data.guest_id, card_id=data.card_id,
                               received=data.received, discount_reason=data.discount_reason,
                               guests_count=order.guests_count, comment=comment)
    except ValidationError as error:
        raise AppError(422, str(error.errors()[0].get("ctx", {}).get("error", "invalid"))) from None

    def mark_closed(sale):
        order.status, order.sale_id = CLOSED, sale.id
        order.closed_by, order.closed_at = actor.id, datetime.now(timezone.utc)
        order.items = [i for i in order.items if i.status == ACCEPTED]

    return sales.create_sale(db, actor, sale_data, before_commit=mark_closed, to_kitchen=False)


def cancel(db: Session, actor: User, order_id: int) -> None:
    order = _open(db, actor, order_id)
    has_items = any(i.status == ACCEPTED for i in order.items)
    if has_items and not has_permission(actor, "money.delete"):
        raise AppError(403, "forbidden")
    order.status, order.closed_by, order.closed_at = CANCELLED, actor.id, datetime.now(timezone.utc)
    kitchen.cancel_for_order(db, actor.tenant_id, order.id)
    if has_items:
        log_action(db, actor, "table_cancel", {"name": order.table.name,
                                               "total": sum(i.unit_price * i.qty for i in order.items if i.status == ACCEPTED)},
                   change=True)
    db.commit()


# ---------- Гость: меню по QR на столе ----------

def _guest_table(db: Session, token: str) -> tuple[DiningTable, Tenant]:
    table = db.scalar(select(DiningTable).where(DiningTable.qr_token == token))
    tenant = db.get(Tenant, table.tenant_id) if table else None
    if not table or table.is_deleted or not table.is_active or not tenant or not tenant.is_active:
        raise AppError(404, "table_not_found")
    return table, tenant


def guest_table(db: Session, token: str) -> GuestTableOut:
    table, tenant = _guest_table(db, token)
    menu = [MenuDish(id=d.id, name_ru=d.name_ru, name_tj=d.name_tj, section=d.section, price=d.price,
                     half_price=None if d.section == COMBO else d.half_price)
            for d in DishRepository(db).list(tenant.id, include_hidden=False)]
    order = _open_orders(db, tenant.id).get(table.id)
    items = [GuestItem(name_ru=i.name_ru, name_tj=i.name_tj, half=i.half, qty=i.qty, unit_price=i.unit_price,
                       status=i.status) for i in (order.items if order else [])]
    total = sum(i.unit_price * i.qty for i in items if i.status == ACCEPTED)
    return GuestTableOut(tenant_name=tenant.name, table_name=table.name, menu=menu, items=items, total=total)


def guest_order(db: Session, token: str, data: GuestOrderIn) -> GuestTableOut:
    table, tenant = _guest_table(db, token)
    db.scalar(select(DiningTable).where(DiningTable.id == table.id).with_for_update())
    order = _open_orders(db, tenant.id).get(table.id)
    if not order:
        order = TableOrder(tenant_id=tenant.id, table_id=table.id, opened_by=None)
        db.add(order)
        db.flush()
    _add_lines(db, tenant.id, order, data.lines, GUEST_ITEM, PENDING, None, data.note.strip())
    db.commit()
    return guest_table(db, token)
