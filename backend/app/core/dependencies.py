"""Общие проверки для HTTP-адресов: кто вошёл, есть ли у него право."""
from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.common.time import is_within_shift, now_in
from app.config import settings
from app.core.permissions import OWNER, effective_permissions
from app.core.security import decode_token
from app.database import get_db
from app.modules.users.models import User
from app.modules.users.repository import UserRepository


def can_work_now(user: User) -> bool:
    """Сейчас рабочее время сотрудника? На владельца смена не действует."""
    if user.role == OWNER:
        return True
    return is_within_shift(user.shift_start, user.shift_end, now_in(user.tenant.timezone).time())


def subscription_days_left(tenant) -> int | None:
    """Сколько дней осталось по подписке (0 — сегодня последний день, < 0 — закончилась). None — без срока."""
    if tenant.paid_until is None:
        return None
    return (tenant.paid_until - now_in(tenant.timezone).date()).days


def subscription_ok(user: User) -> bool:
    """Подписка действует? Хозяина программы пускаем всегда — ему нужна панель всех чайхан."""
    left = subscription_days_left(user.tenant)
    return user.is_platform_admin or left is None or left >= 0


# Пока чайхану не подтвердил администратор программы — открыты только эти адреса
NOT_VERIFIED_ALLOWED = ("/api/auth/", "/api/verification", "/api/chat", "/api/notifications")


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    """Проверяется при каждом запросе: если доступ отключили или смена кончилась — сотрудника выкидывает сразу."""
    user = user_from_token(db, request.cookies.get(settings.cookie_name, ""))
    if (user.tenant.verify_status != "approved" and not user.is_platform_admin
            and not request.url.path.startswith(NOT_VERIFIED_ALLOWED)):
        raise AppError(403, "verification_pending")
    return user


def user_from_token(db: Session, token: str) -> User:
    """Кто вошёл по этому cookie (для обычных запросов и для WebSocket)."""
    payload = decode_token(token)
    if not payload:
        raise AppError(401, "not_authenticated")
    user = UserRepository(db).get_by_id(int(payload["sub"]))
    if not user or user.is_deleted or user.token_version != payload.get("ver") or user.tenant_id != payload.get("tid"):
        raise AppError(401, "not_authenticated")
    if not user.is_active or not user.tenant.is_active:
        raise AppError(401, "tenant_disabled" if not user.tenant.is_active else "access_disabled")
    if not subscription_ok(user):
        raise AppError(401, "subscription_expired")
    if not can_work_now(user):
        raise AppError(401, "outside_shift")
    return user


def has_permission(user: User, permission: str) -> bool:
    """Стоит ли у сотрудника эта галочка (у владельца — все)."""
    return permission in effective_permissions(user.role, user.permissions)


def require_permission(permission: str) -> Callable[..., User]:
    """Пускает только тех, у кого стоит галочка `permission`."""
    return require_any_permission(permission)


def require_any_permission(*permissions: str) -> Callable[..., User]:
    """Пускает тех, у кого есть хотя бы одна из галочек."""

    def checker(user: User = Depends(get_current_user)) -> User:
        if not any(has_permission(user, p) for p in permissions):
            raise AppError(403, "forbidden")
        return user

    return checker
