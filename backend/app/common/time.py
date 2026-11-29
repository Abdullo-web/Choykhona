"""Время: «сейчас» в часовом поясе чайханы и проверка рабочей смены."""
from datetime import datetime, time
from zoneinfo import ZoneInfo


def now_in(timezone: str) -> datetime:
    return datetime.now(ZoneInfo(timezone))


def is_within_shift(start: time | None, end: time | None, now: time) -> bool:
    """Смена «с — до». Пустая или одинаковая — без ограничений. Может идти через полночь (18:00–02:00)."""
    if start is None or end is None or start == end:
        return True
    if start < end:
        return start <= now < end
    return now >= start or now < end
