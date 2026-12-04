"""IP текущего запроса — запоминается один раз в начале запроса, чтобы журнал мог его записать."""
from contextvars import ContextVar

current_ip: ContextVar[str] = ContextVar("current_ip", default="")
# Причина опасного действия (удаление, отмена) — журнал допишет её к записи
danger_reason: ContextVar[str] = ContextVar("danger_reason", default="")
