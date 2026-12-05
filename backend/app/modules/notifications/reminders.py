"""Напоминания в 🔔 — считаются на лету, каждый видит только то, на что есть право:
товар заканчивается, долг гостя давно, вчера не закрыли смену, пора начислить зарплату.
Цифра на 🔔 спрашивается с каждого телефона раз в 30 секунд — для неё напоминания кэшируются на минуту."""
import time
from datetime import date, timedelta

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.business_dates import today_for
from app.core.dependencies import has_permission
from app.modules.users.models import User

GUEST_DEBT_DAYS = 14
PAY_WARN_DAYS = 5  # за сколько дней до конца срока предупредить владельца
TABLE_LONG_MIN = 40  # стол открыт дольше — напомнить
QR_WAIT_MIN = 5  # заказ гостя по QR ждёт официанта


class Reminder(BaseModel):
    kind: str  # low_stock | guest_debt | shift_open | salary
    level: str  # warn | info
    n: int = 0  # сколько (товаров, гостей)
    names: list[str] = []  # первые несколько названий
    names_tj: list[str] = []  # они же по-таджикски (пусто — как names)
    link: str
    key: str = ""  # «что именно»: изменилось — 🔔 снова показывает цифру


def reminders(db: Session, actor: User) -> list[Reminder]:
    today = today_for(actor)
    out: list[Reminder] = []
    can = lambda p: has_permission(actor, p)  # noqa: E731

    # 1. Товар заканчивается — тому, кто закупает (видит цены закупки), а не каждому кассиру
    if can("stock.prices"):
        from app.modules.stock import service as stock

        low = [p for p in stock.overview(db, actor, include_hidden=False).products if p.low]
        if low:
            out.append(Reminder(kind="low_stock", level="warn", n=len(low), names=[p.name_ru for p in low[:4]],
                                names_tj=[p.name_tj for p in low[:4]], link="/stock",
                                key=",".join(str(p.id) for p in low)))

    # 2. Гость должен больше 14 дней
    if can("guest_debts"):
        from app.modules.guests import service as guests

        old = [g for g in guests.list_guests(db, actor, include_hidden=False).guests
               if g.debt > 0 and g.debt_since and (today - g.debt_since).days >= GUEST_DEBT_DAYS]
        if old:
            out.append(Reminder(kind="guest_debt", level="warn", n=len(old), names=[g.name for g in old[:4]], link="/guests",
                                key=",".join(str(g.id) for g in old)))

    # 3. Вчера были продажи, а смену не закрыли
    if can("money.create") or can("money.view_all"):
        from app.modules.sales.models import Sale
        from app.modules.shifts.models import ShiftClose

        yesterday = today - timedelta(days=1)
        sold = db.scalar(select(func.count()).select_from(Sale).where(Sale.tenant_id == actor.tenant_id, Sale.date == yesterday))
        closed = db.scalar(select(func.count()).select_from(ShiftClose).where(
            ShiftClose.tenant_id == actor.tenant_id, ShiftClose.date == yesterday))
        if sold and not closed:
            out.append(Reminder(kind="shift_open", level="warn", link="/money", key=yesterday.isoformat()))

    # 4. Начало месяца — оклад за прошлый месяц ещё не начислен
    if can("users") and today.day <= 7:
        from app.modules.payroll.models import ACCRUAL, PayEntry

        month_start = date(today.year, today.month, 1)
        prev_start = (month_start - timedelta(days=1)).replace(day=1)
        staff = list(db.scalars(select(User).where(User.tenant_id == actor.tenant_id, User.is_deleted.is_(False),
                                                   User.salary_month.is_not(None))))
        done = set(db.scalars(select(PayEntry.user_id).where(
            PayEntry.tenant_id == actor.tenant_id, PayEntry.kind == ACCRUAL,
            PayEntry.date >= prev_start, PayEntry.date < month_start + timedelta(days=7))))
        waiting = [u for u in staff if u.id not in done]
        if waiting:
            out.append(Reminder(kind="salary", level="info", n=len(waiting), names=[u.name for u in waiting[:4]], link="/payroll",
                                key=f"{prev_start:%Y-%m}:" + ",".join(str(u.id) for u in waiting)))
    # 4б. Срок доступа (только если администратор поставил дату; «без срока» — ничего про оплату не видно)
    if can("users") and actor.tenant.paid_until:
        left = (actor.tenant.paid_until - today).days
        if 0 <= left <= PAY_WARN_DAYS:
            out.append(Reminder(kind="access_until", level="warn", n=left,
                                names=[actor.tenant.paid_until.strftime("%d.%m.%Y")], link="/notifications",
                                key=f"{actor.tenant.paid_until}:{left}"))

    # 5. Столы: открыт давно, заказ гостя по QR ждёт, скоро бронь
    if can("sales"):
        from datetime import datetime, timezone

        from app.modules.reservations.models import BOOKED, Reservation
        from app.modules.tables.models import OPEN, PENDING, TableOrder

        now = datetime.now(timezone.utc)
        orders = list(db.scalars(select(TableOrder).where(TableOrder.tenant_id == actor.tenant_id, TableOrder.status == OPEN)))
        # минуты пишем знаком ′ — одинаково на обоих языках; в key их нет, иначе 🔔 мигала бы каждую минуту
        long = sorted(((o.id, o.table.name, int((now - o.created_at).total_seconds() // 60)) for o in orders),
                      key=lambda x: -x[2])
        long = [x for x in long if x[2] >= TABLE_LONG_MIN]
        if long:
            out.append(Reminder(kind="table_long", level="warn", n=len(long),
                                names=[f"{name} — {m}′" for _, name, m in long[:4]], link="/tables",
                                key=",".join(sorted(str(x[0]) for x in long))))
        waiting = [(o.id, o.table.name, int((now - min(i.created_at for i in o.items if i.status == PENDING)).total_seconds() // 60))
                   for o in orders if any(i.status == PENDING for i in o.items)]
        waiting = [x for x in waiting if x[2] >= QR_WAIT_MIN]
        if waiting:
            out.append(Reminder(kind="qr_waiting", level="warn", n=len(waiting),
                                names=[f"{name} — {m}′" for _, name, m in waiting[:4]], link="/tables",
                                key=",".join(sorted(str(x[0]) for x in waiting))))
        soon = list(db.scalars(select(Reservation).where(
            Reservation.tenant_id == actor.tenant_id, Reservation.status == BOOKED,
            Reservation.starts_at >= now - timedelta(minutes=15), Reservation.starts_at <= now + timedelta(minutes=60))
            .order_by(Reservation.starts_at)))
        if soon:
            from zoneinfo import ZoneInfo

            tz = ZoneInfo(actor.tenant.timezone)
            out.append(Reminder(kind="booking_soon", level="info", n=len(soon), link="/tables",
                                key=",".join(str(r.id) for r in soon),
                                names=[f"{r.starts_at.astimezone(tz):%H:%M} {r.name}" + (f" ({r.table.name})" if r.table else "")
                                       for r in soon[:4]]))
    return out


def key(items: list[Reminder]) -> str:
    """Один и тот же набор напоминаний → одна и та же строка (её же считает сайт на странице 🔔)."""
    return "|".join(f"{r.kind}:{r.key or r.n}" for r in items)


CACHE_SECONDS = 60
_cache: dict[int, tuple[float, tuple, list[Reminder]]] = {}


def remember(actor: User, items: list[Reminder]) -> list[Reminder]:
    """Свежий расчёт (страница 🔔) кладём в кэш, чтобы цифра на 🔔 сразу совпала с тем, что человек видел."""
    if len(_cache) > 5000:  # не даём кэшу расти бесконечно
        now = time.monotonic()
        for user_id in [k for k, v in _cache.items() if v[0] < now]:
            _cache.pop(user_id, None)
    _cache[actor.id] = (time.monotonic() + CACHE_SECONDS, _rights(actor), items)
    return items


def _rights(actor: User) -> tuple:
    return (actor.tenant_id, actor.role, tuple(actor.permissions or ()))


def cached(db: Session, actor: User) -> list[Reminder]:
    """Для цифры на 🔔: не чаще раза в минуту на человека. Поменялись права — считаем заново."""
    hit = _cache.get(actor.id)
    if hit and hit[0] > time.monotonic() and hit[1] == _rights(actor):
        return hit[2]
    return remember(actor, reminders(db, actor))
