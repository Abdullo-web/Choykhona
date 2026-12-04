"""Логика входа: первый запуск, вход с защитой от подбора и проверкой смены, выход, смена пароля."""
from datetime import UTC, datetime, timedelta

from fastapi import Request
from sqlalchemy.orm import Session

from app.modules.journal.actions import log_action
from app.common.errors import AppError
from app.config import settings
from app.core.dependencies import can_work_now, subscription_days_left, subscription_ok
from app.core.permissions import OWNER, PERMISSIONS
from app.core.security import hash_password, verify_password
from app.modules.auth.schemas import ChangePasswordIn, LoginIn, MeOut, SetupIn, TenantOut
from app.modules.categories.service import seed_default_categories
from app.modules.journal import models as log
from app.modules.journal.repository import LoginLogRepository
from app.modules.journal.service import client_ip, log_login
from app.modules.tenants.models import Tenant
from app.modules.tenants.repository import TenantRepository
from app.modules.users.models import User
from app.modules.users.repository import UserRepository
from app.modules.users.service import to_out


def needs_setup(db: Session) -> bool:
    return not TenantRepository(db).any_exists()


def setup(db: Session, request: Request, data: SetupIn) -> User:
    if not needs_setup(db):
        raise AppError(409, "already_set_up")
    tenant = TenantRepository(db).add(Tenant(name=data.tenant_name.strip() or "Чайхана"))
    seed_default_categories(db, tenant.id)
    owner = UserRepository(db).add(
        User(
            tenant_id=tenant.id, name=data.name, login=data.login, login_lower=data.login.lower(),
            password_hash=hash_password(data.password), role=OWNER, permissions=PERMISSIONS,
        )
    )
    log_login(db, request, data.login, log.LOGIN_OK, owner)
    db.commit()
    return owner


def login(db: Session, request: Request, data: LoginIn) -> User:
    login_lower = data.login.strip().lower()
    since = datetime.now(UTC) - timedelta(minutes=settings.login_block_minutes)
    ip = client_ip(request)[:64]
    logs = LoginLogRepository(db)
    if (
        logs.count_recent_failures(login_lower, since, ip) >= settings.login_max_attempts
        or logs.count_ip_failures(ip, since) >= settings.login_max_attempts_ip
        or logs.count_recent_failures(login_lower, since) >= settings.login_max_attempts_total
    ):
        raise AppError(429, "too_many_attempts")

    user = UserRepository(db).get_by_login(login_lower)
    if not verify_password(data.password, user.password_hash if user else None):
        log_login(db, request, login_lower, log.WRONG_PASSWORD, user)
        db.commit()
        raise AppError(401, "wrong_password")

    if not user.tenant.is_active:  # всю чайхану отключил администратор программы
        result, code = log.ACCESS_DISABLED, "tenant_disabled"
    elif not user.is_active:  # сотрудника отключил владелец
        result, code = log.ACCESS_DISABLED, "access_disabled"
    elif not subscription_ok(user):
        result, code = log.ACCESS_DISABLED, "subscription_expired"
    elif not can_work_now(user):
        result, code = log.OUTSIDE_SHIFT, "outside_shift"
    else:
        result, code = log.LOGIN_OK, None
    log_login(db, request, login_lower, result, user)
    db.commit()
    if code:
        raise AppError(403, code)
    return user


def logout(db: Session, request: Request, user: User) -> None:
    log_login(db, request, user.login, log.LOGOUT, user)
    db.commit()


def change_password(db: Session, user: User, data: ChangePasswordIn) -> User:
    """После смены все другие устройства выходят (растёт token_version); текущему выдаём новый вход."""
    if not verify_password(data.current_password, user.password_hash):
        raise AppError(400, "wrong_current_password")
    user.password_hash = hash_password(data.new_password)
    user.token_version += 1
    log_action(db, user, "password_change", {"name": user.name}, change=True)
    db.commit()
    return user


def me(user: User) -> MeOut:
    tenant = user.tenant
    return MeOut(user=to_out(user), platform_admin=user.is_platform_admin, tenant=TenantOut(
        id=tenant.id, name=tenant.name, paid_until=tenant.paid_until, days_left=subscription_days_left(tenant),
        has_owner_pin=bool(tenant.owner_pin_hash), verify_status=tenant.verify_status))


def set_owner_pin(db: Session, user: User, data) -> None:
    """Только владелец, с подтверждением своим паролем."""
    if user.role != OWNER:
        raise AppError(403, "forbidden")
    if not verify_password(data.current_password, user.password_hash):
        raise AppError(400, "wrong_current_password")
    user.tenant.owner_pin_hash = hash_password(data.pin) if data.pin else None
    log_action(db, user, "owner_pin_update", {"on": bool(data.pin)}, change=True)
    db.commit()


def my_logins(db: Session, user: User, limit: int = 30) -> list:
    """Последние входы под этим логином (и неудачные попытки) — чтобы заметить чужой вход."""
    from sqlalchemy import select

    from app.modules.auth.schemas import LoginRow
    from app.modules.journal.models import LoginLog

    rows = db.scalars(select(LoginLog).where(LoginLog.login == user.login_lower)
                      .order_by(LoginLog.id.desc()).limit(limit))
    return [LoginRow(created_at=r.created_at, result=r.result, device=r.device or "", ip=r.ip or "") for r in rows]


def logout_everywhere(db: Session, user: User) -> User:
    """Все входы этого человека закрываются; текущему устройству выдаём новый вход."""
    user.token_version += 1
    log_action(db, user, "logout_all", {"name": user.name}, change=True)
    db.commit()
    return user
