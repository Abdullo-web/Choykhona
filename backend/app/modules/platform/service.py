"""Правила админки хозяина программы. Видны общие цифры чайхан (сотрудники, чеки, выручка за 30 дней),
а не их записи. Оплата подписки продлевает срок: от сегодняшнего дня или от конца оплаченного — что позже.
Регистрация с сайта: чайхана создаётся сразу, бесплатно на trial_months месяцев."""
import calendar
from datetime import date, timedelta

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.common.time import now_in
from app.config import settings as app_settings
from app.core.dependencies import subscription_days_left
from app.core.permissions import OWNER, PERMISSIONS
from app.core.security import hash_password
from app.modules.categories.service import seed_default_categories
from app.modules.journal import models as log
from app.modules.journal.actions import log_action
from app.modules.journal.service import log_login
from app.modules.platform.models import PlatformSettings, SubscriptionPayment
from app.modules.platform.schemas import (
    DeleteIn, ExtendIn, OverviewOut, PaymentIn, PaymentOut, PublicInfo, ResetPasswordIn, SettingsIO, SignupIn, StaffRow,
    StaffUpdate, TenantCreate, TenantRow, TenantUpdate, Todo,
)
from app.modules.sales.models import STAFF, Sale
from app.modules.tenants.models import Tenant
from app.modules.users.models import User


def add_months(day: date, months: int) -> date:
    """31 января + 1 месяц = 28 (29) февраля."""
    month = day.month - 1 + months
    year, month = day.year + month // 12, month % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _today() -> date:
    return now_in(app_settings.default_timezone).date()


# ---------- Настройки ----------

def get_settings(db: Session) -> PlatformSettings:
    row = db.get(PlatformSettings, 1)
    if not row:
        row = PlatformSettings(id=1, price_month=0, trial_months=3, signup_open=True, phone="", whatsapp="", telegram="")
        db.add(row)
        db.flush()
    return row


def read_settings(db: Session) -> SettingsIO:
    s = get_settings(db)
    return SettingsIO(price_month=s.price_month, trial_months=s.trial_months, signup_open=s.signup_open,
                      phone=s.phone, whatsapp=s.whatsapp, telegram=s.telegram)


def update_settings(db: Session, actor: User, data: SettingsIO) -> SettingsIO:
    s = get_settings(db)
    for field, value in data.model_dump().items():
        setattr(s, field, value.strip() if isinstance(value, str) else value)
    log_action(db, actor, "platform_settings", {"price": s.price_month, "trial": s.trial_months, "open": s.signup_open})
    db.commit()
    return read_settings(db)


def public_info(db: Session) -> PublicInfo:
    s = read_settings(db)
    db.commit()  # если настроек ещё не было — создались
    return PublicInfo(**s.model_dump())


# ---------- Чайханы ----------

def _status(t: Tenant, left: int | None, paid: int) -> str:
    if not t.is_active:
        return "off"
    if left is None:
        return "unlimited"
    if left < 0:
        return "expired"
    if left <= 7:
        return "soon"
    return "paid" if paid else "trial"


def _rows(db: Session, actor: User, tenant_ids: list[int] | None = None) -> list[TenantRow]:
    since = now_in(actor.tenant.timezone) - timedelta(days=30)
    users = dict(db.execute(select(User.tenant_id, func.count()).where(User.is_deleted.is_(False)).group_by(User.tenant_id)).all())
    owners = {}
    for u in db.scalars(select(User).where(User.role == OWNER, User.is_deleted.is_(False)).order_by(User.id)):
        owners.setdefault(u.tenant_id, u)
    sales = {row[0]: row[1:] for row in db.execute(
        select(Sale.tenant_id, func.count(), func.coalesce(func.sum(Sale.total), 0))
        .where(Sale.created_at >= since, Sale.kind != STAFF).group_by(Sale.tenant_id))}
    last = dict(db.execute(select(Sale.tenant_id, func.max(Sale.created_at)).group_by(Sale.tenant_id)).all())
    paid = dict(db.execute(select(SubscriptionPayment.tenant_id, func.sum(SubscriptionPayment.amount))
                           .group_by(SubscriptionPayment.tenant_id)).all())
    # «Чайхана» самого хозяина программы — служебная (в ней живёт его логин), клиентам её не показываем
    own = set(db.scalars(select(User.tenant_id).where(User.is_platform_admin.is_(True))))
    query = select(Tenant).where(Tenant.id.not_in(own)) if own else select(Tenant)
    query = query.order_by(Tenant.created_at.desc(), Tenant.id.desc())
    if tenant_ids is not None:
        query = query.where(Tenant.id.in_(tenant_ids))
    rows = []
    for t in db.scalars(query):
        owner = owners.get(t.id)
        count, revenue = sales.get(t.id, (0, 0))
        left = subscription_days_left(t)
        rows.append(TenantRow(
            id=t.id, name=t.name, city=t.city, address=t.address, phone=t.phone, whatsapp=t.whatsapp, note=t.note,
            source=t.source, created_at=t.created_at, is_active=t.is_active, paid_until=t.paid_until, days_left=left,
            status=_status(t, left, int(paid.get(t.id, 0))), paid_total=int(paid.get(t.id, 0)),
            owner_id=owner.id if owner else None, owner_name=owner.name if owner else None,
            owner_login=owner.login if owner else None, users=users.get(t.id, 0), sales_30d=int(count),
            revenue_30d=int(revenue), last_sale_at=last.get(t.id), is_mine=t.id == actor.tenant_id,
            verify_status=t.verify_status,
        ))
    return rows


def list_tenants(db: Session, actor: User) -> list[TenantRow]:
    return _rows(db, actor)


def _row(db: Session, actor: User, tenant_id: int) -> TenantRow:
    return _rows(db, actor, [tenant_id])[0]


def _get(db: Session, tenant_id: int) -> Tenant:
    tenant = db.get(Tenant, tenant_id)
    if not tenant:
        raise AppError(404, "not_found")
    return tenant


def _log(db: Session, actor: User, kind: str, tenant: Tenant, extra: dict | None = None) -> None:
    log_action(db, actor, kind, {"name": tenant.name, "active": tenant.is_active,
                                 "paid_until": tenant.paid_until.isoformat() if tenant.paid_until else None, **(extra or {})})


def _login_taken(db: Session, login: str) -> bool:
    return db.scalar(select(User).where(User.login_lower == login.lower(), User.is_deleted.is_(False))) is not None


def _new_tenant(db: Session, name: str, city: str, address: str, phone: str, source: str, paid_until: date | None,
                owner_name: str, login: str, password: str, whatsapp: str = "") -> tuple[Tenant, User]:
    tenant = Tenant(name=name.strip(), city=city.strip(), address=address.strip(), phone=phone.strip(), source=source,
                    whatsapp=whatsapp.strip(), paid_until=paid_until)
    db.add(tenant)
    db.flush()
    seed_default_categories(db, tenant.id)
    owner = User(tenant_id=tenant.id, name=owner_name, login=login, login_lower=login.lower(),
                 password_hash=hash_password(password), role=OWNER, permissions=PERMISSIONS)
    db.add(owner)
    db.flush()
    return tenant, owner


def create_tenant(db: Session, actor: User, data: TenantCreate) -> TenantRow:
    if _login_taken(db, data.login):
        raise AppError(409, "login_taken")
    tenant, _ = _new_tenant(db, data.name, data.city, data.address, data.phone, "admin", data.paid_until,
                            data.owner_name, data.login, data.password, data.whatsapp)
    _log(db, actor, "tenant_create", tenant)
    db.commit()
    return _row(db, actor, tenant.id)


def update_tenant(db: Session, actor: User, tenant_id: int, data: TenantUpdate) -> TenantRow:
    tenant = _get(db, tenant_id)
    if data.is_active is False and tenant.id == actor.tenant_id:
        raise AppError(422, "cannot_disable_own")  # иначе хозяин сам себя выключит
    for field in ("name", "city", "address", "phone", "whatsapp", "note"):
        value = getattr(data, field)
        if value is not None:
            setattr(tenant, field, value.strip())
    if data.is_active is not None:
        tenant.is_active = data.is_active
    if data.no_limit:
        tenant.paid_until = None
    elif data.paid_until is not None:
        tenant.paid_until = data.paid_until
    _log(db, actor, "tenant_update", tenant)
    db.commit()
    return _row(db, actor, tenant.id)


def _extended(tenant: Tenant, months: int) -> date:
    today = now_in(tenant.timezone).date()
    start = max(today - timedelta(days=1), tenant.paid_until or today - timedelta(days=1))
    return add_months(start, months)


def extend(db: Session, actor: User, tenant_id: int, data: ExtendIn) -> TenantRow:
    """Продлить бесплатно (подарок, компенсация)."""
    tenant = _get(db, tenant_id)
    tenant.paid_until = _extended(tenant, data.months)
    _log(db, actor, "tenant_update", tenant)
    db.commit()
    return _row(db, actor, tenant.id)


def add_payment(db: Session, actor: User, tenant_id: int, data: PaymentIn) -> TenantRow:
    """Чайхана заплатила — записываем оплату и продлеваем срок."""
    tenant = _get(db, tenant_id)
    tenant.paid_until = _extended(tenant, data.months)
    db.add(SubscriptionPayment(tenant_id=tenant.id, amount=data.amount, months=data.months, method=data.method,
                               date=_today(), comment=data.comment.strip(), paid_until_after=tenant.paid_until,
                               author_id=actor.id))
    _log(db, actor, "subscription_payment", tenant, {"amount": data.amount, "months": data.months})
    db.commit()
    return _row(db, actor, tenant.id)


def list_payments(db: Session, actor: User, tenant_id: int | None = None) -> list[PaymentOut]:
    query = select(SubscriptionPayment).order_by(SubscriptionPayment.date.desc(), SubscriptionPayment.id.desc()).limit(300)
    if tenant_id:
        query = query.where(SubscriptionPayment.tenant_id == tenant_id)
    return [PaymentOut(id=p.id, tenant_id=p.tenant_id, tenant_name=p.tenant.name, amount=p.amount, months=p.months,
                       method=p.method, date=p.date, comment=p.comment, paid_until_after=p.paid_until_after)
            for p in db.scalars(query)]


def delete_payment(db: Session, actor: User, payment_id: int) -> None:
    """Ошибочную оплату убираем; срок назад не откатываем сами — его правят датой в карточке."""
    payment = db.get(SubscriptionPayment, payment_id)
    if not payment:
        raise AppError(404, "not_found")
    _log(db, actor, "subscription_payment_delete", payment.tenant, {"amount": payment.amount, "months": payment.months})
    db.delete(payment)
    db.commit()


def reset_owner_password(db: Session, actor: User, tenant_id: int, data: ResetPasswordIn) -> None:
    """Владелец забыл пароль — хозяин программы ставит новый (все входы владельца закрываются)."""
    tenant = _get(db, tenant_id)
    owner = db.scalar(select(User).where(User.tenant_id == tenant.id, User.role == OWNER, User.is_deleted.is_(False))
                      .order_by(User.id))
    if not owner:
        raise AppError(404, "not_found")
    owner.password_hash = hash_password(data.password)
    owner.token_version += 1
    _log(db, actor, "tenant_password", tenant, {"login": owner.login})
    db.commit()


def _admin_tenant_ids(db: Session) -> set[int]:
    return set(db.scalars(select(User.tenant_id).where(User.is_platform_admin.is_(True))))


def _client(db: Session, tenant_id: int) -> Tenant:
    """Чайхана-клиент (служебную чайхану хозяина программы так не трогаем)."""
    if tenant_id in _admin_tenant_ids(db):
        raise AppError(422, "cannot_touch_own")
    return _get(db, tenant_id)


def staff(db: Session, actor: User, tenant_id: int) -> list[StaffRow]:
    from app.modules.journal.models import LOGIN_OK, LoginLog

    _client(db, tenant_id)
    last = dict(db.execute(select(LoginLog.user_id, func.max(LoginLog.created_at))
                           .where(LoginLog.tenant_id == tenant_id, LoginLog.result == LOGIN_OK).group_by(LoginLog.user_id)).all())
    users = db.scalars(select(User).where(User.tenant_id == tenant_id, User.is_deleted.is_(False)).order_by(User.id))
    return [StaffRow(id=u.id, name=u.name, login=u.login, role=u.role, is_active=u.is_active, last_login_at=last.get(u.id))
            for u in users]


def update_staff(db: Session, actor: User, tenant_id: int, user_id: int, data: StaffUpdate) -> list[StaffRow]:
    """Помощь клиенту: отключить / включить сотрудника, поставить новый пароль (его входы закрываются)."""
    tenant = _client(db, tenant_id)
    user = db.scalar(select(User).where(User.id == user_id, User.tenant_id == tenant.id, User.is_deleted.is_(False)))
    if not user:
        raise AppError(404, "not_found")
    if data.is_active is not None:
        user.is_active = data.is_active
        user.token_version += 0 if data.is_active else 1
    if data.password:
        user.password_hash = hash_password(data.password)
        user.token_version += 1
    _log(db, actor, "tenant_staff", tenant, {"login": user.login, "active": user.is_active, "password": bool(data.password)})
    db.commit()
    return staff(db, actor, tenant.id)


def delete_tenant(db: Session, actor: User, tenant_id: int, data: DeleteIn) -> None:
    """Удалить чайхану навсегда со всеми её данными. Перед этим — резервная копия базы.
    Для защиты нужно вписать название чайханы."""
    from sqlalchemy import delete

    from app.modules.tenants.wipe import wipe
    from app.modules.categories.models import Category

    tenant = _client(db, tenant_id)
    if data.confirm_name.strip().lower() != tenant.name.strip().lower():
        raise AppError(422, "confirm_name_mismatch")
    try:
        from app.worker import backup_database

        backup_database()
    except Exception:  # копия не получилась — не удаляем
        raise AppError(500, "backup_failed") from None
    name = tenant.name
    wipe(db, tenant.id)  # всё, кроме владельцев и категорий
    db.execute(delete(SubscriptionPayment).where(SubscriptionPayment.tenant_id == tenant.id))
    db.execute(delete(Category).where(Category.tenant_id == tenant.id))
    db.execute(delete(User).where(User.tenant_id == tenant.id))
    db.delete(tenant)
    log_action(db, actor, "tenant_delete", {"name": name})
    db.commit()


INACTIVE_DAYS = 3  # столько дней без чеков — «может, бросили программу?»


def _todo(db: Session, rows: list[TenantRow]) -> list[Todo]:
    """Дела на сегодня: новые чайханы на проверке, подписка кончается или кончилась, давно нет продаж, чаты."""
    from app.modules.notifications.service import admin_unread

    now = now_in(app_settings.default_timezone)
    out: list[Todo] = []
    for r in rows:
        if r.is_mine or not r.is_active:
            continue
        base = {"tenant_id": r.id, "tenant_name": r.name, "phone": r.phone}
        if r.verify_status == "pending":
            out.append(Todo(kind="verify", **base))
            continue
        if r.verify_status != "approved":
            continue
        if r.status == "soon":
            out.append(Todo(kind="soon", n=r.days_left or 0, **base))
        elif r.status == "expired":
            out.append(Todo(kind="expired", n=-(r.days_left or 0), **base))
        since = r.last_sale_at or r.created_at
        idle = (now - since).days
        if idle >= INACTIVE_DAYS:
            out.append(Todo(kind="inactive", n=idle, **base))
    chats = admin_unread(db).chat
    if chats:
        out.append(Todo(kind="chat", n=chats))
    order = {"verify": 0, "expired": 1, "soon": 2, "chat": 3, "inactive": 4}
    return sorted(out, key=lambda x: order[x.kind])


def overview(db: Session, actor: User) -> OverviewOut:
    rows = _rows(db, actor)
    today = _today()
    month_start = today.replace(day=1)
    prev_start = (month_start - timedelta(days=1)).replace(day=1)

    def income(start: date, end: date) -> int:
        return int(db.scalar(select(func.coalesce(func.sum(SubscriptionPayment.amount), 0)).where(
            SubscriptionPayment.date >= start, SubscriptionPayment.date < end)))

    def created_since(days: int) -> int:
        border = now_in(app_settings.default_timezone) - timedelta(days=days)
        return sum(1 for r in rows if r.created_at >= border and not r.is_mine)

    count = lambda status: sum(1 for r in rows if r.status == status)  # noqa: E731
    return OverviewOut(
        tenants=sum(1 for r in rows if r.is_active), trial=count("trial"), paid=count("paid"),
        soon=count("soon"), expired=count("expired"), off=count("off"),
        signups_7d=created_since(7), signups_30d=created_since(30),
        income_month=income(month_start, add_months(month_start, 1)), income_prev_month=income(prev_start, month_start),
        recent=[r for r in rows if not r.is_mine][:5],
        todo=_todo(db, rows),
    )


# ---------- Сайт: регистрация ----------

def signup(db: Session, request: Request, data: SignupIn) -> User:
    s = get_settings(db)
    if not s.signup_open:
        raise AppError(403, "signup_closed")
    if _login_taken(db, data.login):
        raise AppError(409, "login_taken")
    paid_until = None  # срок (пробные месяцы) начнётся, когда администратор подтвердит чайхану
    try:
        tenant, owner = _new_tenant(db, data.tenant_name, data.city, data.address, data.phone, "signup", paid_until,
                                    data.owner_name, data.login, data.password, data.whatsapp or data.phone)
    except IntegrityError:  # тот же логин заняли в ту же секунду с другого телефона
        db.rollback()
        raise AppError(409, "login_taken") from None
    tenant.verify_status = "draft"  # сначала — фото и телефон на проверку
    log_login(db, request, data.login, log.LOGIN_OK, owner)
    db.commit()
    return owner




def support_login(db: Session, actor: User, tenant_id: int) -> User:
    tenant = db.get(Tenant, tenant_id)
    if not tenant or tenant.id == actor.tenant_id:
        raise AppError(404, "not_found")
    if not tenant.is_active:
        raise AppError(422, "tenant_disabled")
    owner = db.scalar(select(User).where(User.tenant_id == tenant_id, User.role == OWNER, User.is_deleted.is_(False))
                      .order_by(User.id).limit(1))
    if not owner:
        raise AppError(404, "not_found")
    log_action(db, owner, "support_login", {"admin": actor.name}, change=False)  # чайхана видит это в своём журнале
    _log(db, actor, "tenant_support", tenant)
    db.commit()
    return owner
