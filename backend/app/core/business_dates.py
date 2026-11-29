"""Правило «задним числом» для всех записей (деньги, склад, продажи).
Без права «backdate» можно записывать и удалять только сегодняшним днём (по часам чайханы)."""
from datetime import date

from app.common.errors import AppError
from app.common.time import now_in
from app.core.dependencies import has_permission
from app.modules.users.models import User


def today_for(user: User) -> date:
    """Сегодня по часам чайханы."""
    return now_in(user.tenant.timezone).date()


def check_date_allowed(user: User, day: date) -> None:
    """Можно ли записать на этот день. Будущие даты — никому."""
    today = today_for(user)
    if day > today:
        raise AppError(422, "future_date")
    if day < today and not has_permission(user, "backdate"):
        raise AppError(403, "backdate_forbidden")


def can_touch_day(user: User, day: date) -> bool:
    """Можно ли удалять запись этого дня."""
    return day >= today_for(user) or has_permission(user, "backdate")
