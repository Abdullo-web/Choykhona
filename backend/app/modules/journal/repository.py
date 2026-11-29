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

    def count_recent_failures(self, login_lower: str, since: datetime) -> int:
        """Неверные пароли после `since` и после последнего успешного входа."""
        last_ok = self.db.scalar(
            select(func.max(LoginLog.created_at)).where(LoginLog.login == login_lower, LoginLog.result == LOGIN_OK)
        )
        start = max(since, last_ok) if last_ok else since
        return self.db.scalar(
            select(func.count()).where(
                LoginLog.login == login_lower,
                LoginLog.result == WRONG_PASSWORD,
                LoginLog.created_at > start,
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
