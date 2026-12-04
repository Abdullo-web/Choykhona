"""Запись в журнал действий. Вызывается внутри действия ДО commit — сохраняется вместе с ним или никак."""
from sqlalchemy.orm import Session

from app.common.request_context import current_ip, danger_reason
from app.modules.journal.models import ActionLog
from app.modules.users.models import User


def log_action(db: Session, actor: User, kind: str, data: dict | None = None, change: bool | None = None) -> None:
    """kind — вид записи; change — удаление или изменение (по умолчанию — по окончанию _delete / _update)."""
    is_change = change if change is not None else kind.endswith(("_delete", "_update"))
    data = dict(data or {})
    if danger_reason.get() and "reason" not in data:
        data["reason"] = danger_reason.get()
    db.add(ActionLog(tenant_id=actor.tenant_id, user_id=actor.id, kind=kind, is_change=is_change,
                     data=data, ip=current_ip.get()[:64]))
