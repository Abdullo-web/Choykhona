"""Журнал входов: запись попыток и выдача списка за период."""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import Request
from sqlalchemy.orm import Session

from app.common.device import describe_device
from app.modules.journal.models import LoginLog
from app.modules.journal.repository import ActionLogRepository, LoginLogRepository
from app.modules.journal.schemas import ActionOut, LoginLogOut
from app.modules.users.models import User


def client_ip(request: Request) -> str:
    return request.client.host if request.client else ""


def log_login(db: Session, request: Request, login: str, result: str, user: User | None = None) -> None:
    """Добавляет запись в журнал (сохранится вместе с остальным действием при commit)."""
    LoginLogRepository(db).add(
        LoginLog(
            tenant_id=user.tenant_id if user else None,
            user_id=user.id if user else None,
            login=login.strip().lower()[:64],
            result=result,
            ip=client_ip(request)[:64],
            device=describe_device(request.headers.get("user-agent"))[:64],
        )
    )


def _bounds(actor: User, date_from: date, date_to: date) -> tuple[datetime, datetime]:
    """Период по времени чайханы: с начала date_from до конца date_to."""
    tz = ZoneInfo(actor.tenant.timezone)
    return datetime.combine(date_from, time.min, tz), datetime.combine(date_to + timedelta(days=1), time.min, tz)


def list_actions(db: Session, actor: User, date_from: date, date_to: date, changes_only: bool) -> list[ActionOut]:
    start, end = _bounds(actor, date_from, date_to)
    return [
        ActionOut(id=a.id, kind=a.kind, is_change=a.is_change, data=a.data, user_name=a.user.name, ip=a.ip,
                  created_at=a.created_at)
        for a in ActionLogRepository(db).list_for_tenant(actor.tenant_id, start, end, changes_only)
    ]


def list_logins(db: Session, actor: User, date_from: date, date_to: date) -> list[LoginLogOut]:
    """Входы своей чайханы с date_from по date_to включительно (даты — по времени чайханы)."""
    start, end = _bounds(actor, date_from, date_to)
    rows = LoginLogRepository(db).list_for_tenant(actor.tenant_id, start, end)
    return [
        LoginLogOut(
            id=r.id, user_id=r.user_id, user_name=r.user.name if r.user else None, login=r.login,
            result=r.result, ip=r.ip, device=r.device, created_at=r.created_at,
        )
        for r in rows
    ]
