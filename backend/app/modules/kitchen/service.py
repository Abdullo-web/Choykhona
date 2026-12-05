"""Правила экрана кухни.
- Тикеты создают продажи и столы (add_ticket); повар меняет статус: новый → готовится → готово.
- «Готово» можно вернуть обратно в «готовится» (нажал по ошибке).
- Экран показывает только последние 12 часов: забытые тикеты не копятся на экране."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.common.time import now_in
from app.modules.kitchen.models import CANCELLED, COOKING, NEW, READY, KitchenItem, KitchenTicket
from app.modules.kitchen.schemas import BoardOut, KitchenItemOut, TicketOut
from app.modules.menu.models import COMBO, Dish
from app.modules.tenants.models import Tenant
from app.modules.users.models import User

SHOW_HOURS = 12
READY_MINUTES = 30


@dataclass
class Line:
    dish: Dish
    half: bool
    qty: int
    note: str = ""


def _kitchen_items(lines: list[Line]) -> list[KitchenItem]:
    """Блюда для повара. Комбо раскрываем: повару важно «плов ×1», а не «бизнес-ланч»."""
    items: list[KitchenItem] = []
    for line in lines:
        parts = ([(c.dish, c.qty * line.qty, False) for c in line.dish.combo_items]
                 if line.dish.section == COMBO else [(line.dish, line.qty, line.half)])
        for dish, qty, half in parts:
            if not dish.to_kitchen:
                continue
            same = next((i for i in items if i.name_ru == dish.name_ru and i.half == half and not line.note
                         and not i.note), None)
            if same:
                same.qty += qty
            else:
                items.append(KitchenItem(name_ru=dish.name_ru, name_tj=dish.name_tj, half=half, qty=qty,
                                         note=line.note[:120]))
    return items


def add_ticket(db: Session, tenant_id: int, label: str, source: str, lines: list[Line], *, author_id: int | None = None,
               note: str = "", table_order_id: int | None = None, sale_id: int | None = None) -> KitchenTicket | None:
    """Создаёт тикет (без commit — в том же действии, что и продажа или заказ). Нечего готовить — не создаёт."""
    items = _kitchen_items(lines)
    if not items:
        return None
    tz = db.scalar(select(Tenant.timezone).where(Tenant.id == tenant_id)) or "UTC"
    day_start = now_in(tz).replace(hour=0, minute=0, second=0, microsecond=0)
    last = db.scalar(select(func.max(KitchenTicket.number))
                     .where(KitchenTicket.tenant_id == tenant_id, KitchenTicket.created_at >= day_start)) or 0
    ticket = KitchenTicket(tenant_id=tenant_id, number=last + 1, label=label[:60], source=source, status=NEW,
                           note=note[:200], author_id=author_id, table_order_id=table_order_id, sale_id=sale_id,
                           items=items)
    db.add(ticket)
    db.flush()
    return ticket


def cancel_for_order(db: Session, tenant_id: int, order_id: int) -> None:
    """Счёт стола отменён — его неготовые тикеты убираем с экрана."""
    for ticket in db.scalars(select(KitchenTicket).where(
            KitchenTicket.tenant_id == tenant_id, KitchenTicket.table_order_id == order_id,
            KitchenTicket.status.in_((NEW, COOKING)))):
        ticket.status = CANCELLED


def _out(ticket: KitchenTicket, authors: dict[int, str]) -> TicketOut:
    return TicketOut(
        id=ticket.id, number=ticket.number, label=ticket.label, source=ticket.source, status=ticket.status,
        note=ticket.note, author_name=authors.get(ticket.author_id), created_at=ticket.created_at,
        started_at=ticket.started_at, ready_at=ticket.ready_at,
        items=[KitchenItemOut(name_ru=i.name_ru, name_tj=i.name_tj, half=i.half, qty=i.qty, note=i.note)
               for i in ticket.items])


def _authors(db: Session, rows) -> dict[int, str]:
    ids = {t.author_id for t in rows if t.author_id}
    return dict(db.execute(select(User.id, User.name).where(User.id.in_(ids))).all()) if ids else {}


def board(db: Session, actor: User) -> BoardOut:
    now = datetime.now(timezone.utc)
    rows = list(db.scalars(select(KitchenTicket).where(
        KitchenTicket.tenant_id == actor.tenant_id, KitchenTicket.created_at >= now - timedelta(hours=SHOW_HOURS),
        KitchenTicket.status.in_((NEW, COOKING, READY))).order_by(KitchenTicket.created_at, KitchenTicket.id)))
    authors = _authors(db, rows)
    active = [_out(t, authors) for t in rows if t.status in (NEW, COOKING)]
    ready_since = now - timedelta(minutes=READY_MINUTES)
    ready = [_out(t, authors) for t in sorted((t for t in rows if t.status == READY and t.ready_at
                                              and t.ready_at >= ready_since), key=lambda t: t.ready_at, reverse=True)]
    return BoardOut(now=now, tickets=active, ready=ready)


def set_status(db: Session, actor: User, ticket_id: int, status: str) -> TicketOut:
    ticket = db.scalar(select(KitchenTicket).where(KitchenTicket.id == ticket_id,
                                                   KitchenTicket.tenant_id == actor.tenant_id).with_for_update())
    if not ticket or ticket.status == CANCELLED:
        raise AppError(404, "not_found")
    now = datetime.now(timezone.utc)
    if status == COOKING and not ticket.started_at:
        ticket.started_at = now
    if status == READY:
        ticket.ready_at = now
        ticket.started_at = ticket.started_at or now
    if status != READY:
        ticket.ready_at = None
    if status == NEW:
        ticket.started_at = None
    ticket.status = status
    db.commit()
    db.refresh(ticket)
    author = db.get(User, ticket.author_id) if ticket.author_id else None
    return _out(ticket, {author.id: author.name} if author else {})

