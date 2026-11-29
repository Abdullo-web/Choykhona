"""IP текущего запроса — запоминается один раз в начале запроса, чтобы журнал мог его записать."""
from contextvars import ContextVar

current_ip: ContextVar[str] = ContextVar("current_ip", default="")
