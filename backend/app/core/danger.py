"""Опасные действия (удалить чек, запись денег, движение склада, казан, оплату, сотрудника, отменить счёт стола):
- причина обязательна (заголовок X-Reason) — пишется в журнал вместе с действием;
- если владелец задал PIN — нужен PIN владельца (заголовок X-Owner-Pin). 5 неверных попыток — пауза 10 минут."""
from urllib.parse import unquote

from fastapi import Depends, Request

from app.common import live
from app.common.errors import AppError
from app.common.request_context import danger_reason
from app.core.dependencies import get_current_user
from app.core.security import verify_password
from app.modules.users.models import User

MAX_TRIES = 5
LOCK_SECONDS = 600


def _too_many(key: str, add: bool) -> bool:
    try:
        r = live.sync_redis()
        if add:
            n = r.incr(key)
            if n == 1:
                r.expire(key, LOCK_SECONDS)
            return n > MAX_TRIES
        return int(r.get(key) or 0) >= MAX_TRIES
    except Exception:  # Redis недоступен — не мешаем работе
        return False


async def confirm_danger(request: Request, user: User = Depends(get_current_user)) -> User:
    """async — чтобы причина (ContextVar) дошла до самого действия и попала в журнал."""
    reason = unquote(request.headers.get("X-Reason", "")).strip()
    if len(reason) < 3:
        raise AppError(422, "reason_required")
    pin_hash = user.tenant.owner_pin_hash
    if pin_hash:
        key = f"owner_pin_fail:{user.tenant_id}"
        if _too_many(key, add=False):
            raise AppError(429, "owner_pin_locked")
        pin = request.headers.get("X-Owner-Pin", "").strip()
        if not pin:
            raise AppError(403, "owner_pin_required")
        if not verify_password(pin, pin_hash):
            _too_many(key, add=True)
            raise AppError(403, "owner_pin_wrong")
    danger_reason.set(reason[:200])
    return user
