"""Брони: создать (стол свободен в это время?), изменить статус, список на день; статистика столов."""
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.modules.categories.models import Category
from app.modules.journal.actions import log_action
from app.modules.money.models import Transaction
from app.modules.reservations.models import ACTIVE, BOOKED, Reservation
from app.modules.reservations.schemas import (
    NextReservation, ReservationIn, ReservationOut, StatsOut, StatusIn, TableStat,
)
from app.modules.sales.models import Sale
from app.modules.tables.models import CLOSED, DiningTable, TableOrder
from app.modules.users.models import User

PREPAY_CATEGORY = "Банкеты и тои"


def _tz(actor: User) -> ZoneInfo:
    return ZoneInfo(actor.tenant.timezone)


def _out(r: Reservation) -> ReservationOut:
    return ReservationOut(id=r.id, table_id=r.table_id, table_name=r.table.name if r.table else None, name=r.name,
                          phone=r.phone, guests=r.guests, starts_at=r.starts_at, minutes=r.minutes, prepay=r.prepay,
                          comment=r.comment, status=r.status, author_name=r.author.name)


def _get(db: Session, actor: User, rid: int) -> Reservation:
    r = db.get(Reservation, rid)
    if not r or r.tenant_id != actor.tenant_id:
        raise AppError(404, "not_found")
    return r


def _check_table(db: Session, actor: User, table_id: int | None, starts: datetime, minutes: int, skip_id: int | None = None):
    if table_id is None:
        return
    table = db.get(DiningTable, table_id)
    if not table or table.tenant_id != actor.tenant_id or table.is_deleted:
        raise AppError(422, "table_invalid")
    ends = starts + timedelta(minutes=minutes)
    for other in db.scalars(select(Reservation).where(
            Reservation.tenant_id == actor.tenant_id, Reservation.table_id == table_id, Reservation.status.in_(ACTIVE),
            Reservation.starts_at < ends, Reservation.starts_at > starts - timedelta(hours=24))):
        if other.id != skip_id and other.starts_at + timedelta(minutes=other.minutes) > starts:
            raise AppError(409, "table_reserved", name=other.name,
                           time=other.starts_at.astimezone(_tz(actor)).strftime("%H:%M"))


def list_day(db: Session, actor: User, day: date) -> list[ReservationOut]:
    tz = _tz(actor)
    start = datetime.combine(day, time(0), tz)
    rows = db.scalars(select(Reservation).where(Reservation.tenant_id == actor.tenant_id,
                                                Reservation.starts_at >= start, Reservation.starts_at < start + timedelta(days=1))
                      .order_by(Reservation.starts_at))
    return [_out(r) for r in rows]


def create(db: Session, actor: User, data: ReservationIn) -> ReservationOut:
    starts = data.starts_at if data.starts_at.tzinfo else data.starts_at.replace(tzinfo=_tz(actor))
    _check_table(db, actor, data.table_id, starts, data.minutes)
    r = Reservation(tenant_id=actor.tenant_id, table_id=data.table_id, name=data.name, phone=data.phone.strip(),
                    guests=data.guests, starts_at=starts, minutes=data.minutes, prepay=data.prepay,
                    comment=data.comment.strip(), status=BOOKED, author_id=actor.id)
    if data.prepay:
        cat = db.scalar(select(Category).where(Category.tenant_id == actor.tenant_id, Category.type == "income",
                                               Category.name_ru == PREPAY_CATEGORY))
        if not cat:
            from app.modules.shifts.service import other_category

            cat = other_category(db, actor.tenant_id, "income")
        t = Transaction(tenant_id=actor.tenant_id, type="income", amount=data.prepay, category_id=cat.id,
                        method=data.prepay_method, date=datetime.now(_tz(actor)).date(), author_id=actor.id,
                        comment=f"Предоплата брони: {data.name}, {starts.astimezone(_tz(actor)):%d.%m %H:%M}"[:200])
        db.add(t)
        db.flush()
        r.transaction_id = t.id
    db.add(r)
    db.flush()
    log_action(db, actor, "reservation_create", {"name": r.name, "at": starts.astimezone(_tz(actor)).strftime("%d.%m %H:%M"),
                                                 "guests": r.guests, "prepay": r.prepay})
    db.commit()
    db.refresh(r)
    return _out(r)


def update(db: Session, actor: User, rid: int, data: ReservationIn) -> ReservationOut:
    r = _get(db, actor, rid)
    starts = data.starts_at if data.starts_at.tzinfo else data.starts_at.replace(tzinfo=_tz(actor))
    _check_table(db, actor, data.table_id, starts, data.minutes, skip_id=r.id)
    r.table_id, r.name, r.phone, r.guests = data.table_id, data.name, data.phone.strip(), data.guests
    r.starts_at, r.minutes, r.comment = starts, data.minutes, data.comment.strip()
    log_action(db, actor, "reservation_update", {"name": r.name, "at": starts.astimezone(_tz(actor)).strftime("%d.%m %H:%M")})
    db.commit()
    db.refresh(r)
    return _out(r)


def set_status(db: Session, actor: User, rid: int, data: StatusIn) -> ReservationOut:
    r = _get(db, actor, rid)
    refunded = 0
    if data.status == "cancelled" and data.refund and r.prepay and r.status != "cancelled":
        from app.modules.shifts.service import other_category

        cat = other_category(db, actor.tenant_id, "expense")
        db.add(Transaction(tenant_id=actor.tenant_id, type="expense", amount=r.prepay, category_id=cat.id,
                           method=data.refund_method, date=datetime.now(_tz(actor)).date(), author_id=actor.id,
                           comment=f"Возврат предоплаты брони: {r.name}"[:200]))
        refunded = r.prepay
    r.status = data.status
    log_action(db, actor, "reservation_status", {"name": r.name, "status": data.status, "refund": refunded},
               change=data.status == "cancelled")
    db.commit()
    db.refresh(r)
    return _out(r)


def next_for_tables(db: Session, tenant_id: int, now: datetime, hours: int = 3) -> dict[int, NextReservation]:
    """Ближайшая бронь каждого стола (в ближайшие часы) — плашка «Бронь 19:00» на столе."""
    rows = db.scalars(select(Reservation).where(
        Reservation.tenant_id == tenant_id, Reservation.status == BOOKED, Reservation.table_id.is_not(None),
        Reservation.starts_at >= now - timedelta(minutes=30), Reservation.starts_at <= now + timedelta(hours=hours))
        .order_by(Reservation.starts_at))
    out: dict[int, NextReservation] = {}
    for r in rows:
        out.setdefault(r.table_id, NextReservation(id=r.id, name=r.name, guests=r.guests, starts_at=r.starts_at))
    return out


def stats(db: Session, actor: User, days: int = 7) -> StatsOut:
    """Сколько счетов было за каждым столом, сколько в среднем сидели, выручка."""
    since = datetime.now(_tz(actor)) - timedelta(days=days)
    rows = db.execute(
        select(TableOrder, Sale.total).outerjoin(Sale, Sale.id == TableOrder.sale_id)
        .where(TableOrder.tenant_id == actor.tenant_id, TableOrder.status == CLOSED, TableOrder.closed_at.is_not(None),
               TableOrder.created_at >= since)
    ).all()
    acc: dict[int, dict] = defaultdict(lambda: {"name": "", "orders": 0, "minutes": 0, "revenue": 0})
    for order, total in rows:
        a = acc[order.table_id]
        a["name"] = order.table.name
        a["orders"] += 1
        a["minutes"] += max(0, int((order.closed_at - order.created_at).total_seconds() // 60))
        a["revenue"] += total or 0
    tables = [TableStat(table_id=tid, table_name=a["name"], orders=a["orders"], total_minutes=a["minutes"],
                        avg_minutes=a["minutes"] // a["orders"], revenue=a["revenue"]) for tid, a in acc.items()]
    tables.sort(key=lambda s: -s.revenue)
    n = sum(s.orders for s in tables)
    return StatsOut(days=days, tables=tables, orders=n, avg_minutes=(sum(s.total_minutes for s in tables) // n) if n else 0)
