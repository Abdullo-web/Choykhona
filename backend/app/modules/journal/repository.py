"""Работа с таблицей журнала входов."""
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.journal.models import LOGIN_OK, WRONG_PASSWORD, ActionLog, LoginLog


class LoginLogRepository:
    def __init__(self, db: Session):
        self.db = db

    def add(self, entry: LoginLog) -> None:
        self.db.add(entry)

    def count_recent_failures(self, login_lower: str, since: datetime, ip: str | None = None) -> int:
        """Неверные пароли к логину после `since` и после последнего успешного входа.
        С `ip` — только попытки с этого адреса (и успешный вход тоже считается только с него)."""
        same_ip = [LoginLog.ip == ip] if ip is not None else []
        last_ok = self.db.scalar(
            select(func.max(LoginLog.created_at)).where(
                LoginLog.login == login_lower, LoginLog.result == LOGIN_OK, *same_ip
            )
        )
        start = max(since, last_ok) if last_ok else since
        return self.db.scalar(
            select(func.count()).where(
                LoginLog.login == login_lower,
                LoginLog.result == WRONG_PASSWORD,
                LoginLog.created_at > start,
                *same_ip,
            )
        )

    def count_ip_failures(self, ip: str, since: datetime) -> int:
        """Неверные пароли с одного адреса к любым логинам — так видно перебор многих логинов подряд."""
        return self.db.scalar(
            select(func.count()).where(
                LoginLog.ip == ip, LoginLog.result == WRONG_PASSWORD, LoginLog.created_at > since
            )
        )

    def list_for_tenant(self, tenant_id: int, start: datetime, end: datetime, limit: int = 500) -> list[LoginLog]:
        return list(
            self.db.scalars(
                select(LoginLog)
                .where(LoginLog.tenant_id == tenant_id, LoginLog.created_at >= start, LoginLog.created_at < end)
                .order_by(LoginLog.created_at.desc())
                .limit(limit)
            )
        )


class ActionLogRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_for_tenant(self, tenant_id: int, start: datetime, end: datetime, changes_only: bool,
                        limit: int = 1000) -> list[ActionLog]:
        query = select(ActionLog).where(
            ActionLog.tenant_id == tenant_id, ActionLog.created_at >= start, ActionLog.created_at < end
        )
        if changes_only:
            query = query.where(ActionLog.is_change.is_(True))
        return list(self.db.scalars(query.order_by(ActionLog.created_at.desc(), ActionLog.id.desc()).limit(limit)))
