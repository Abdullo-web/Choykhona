"""Живые обновления: сервер сообщает телефону сотрудника «твой доступ изменился» через Redis → WebSocket.
Если Redis недоступен — действие всё равно сохраняется, а сайт узнает об изменении при обычной проверке (раз в 30 с)."""
import logging

import redis
import redis.asyncio

from app.config import settings

log = logging.getLogger(__name__)
_sync_client: redis.Redis | None = None


def access_channel(user_id: int) -> str:
    return f"access:{user_id}"


def sync_redis() -> redis.Redis:
    global _sync_client
    if _sync_client is None:
        _sync_client = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1)
    return _sync_client


def async_redis() -> redis.asyncio.Redis:
    return redis.asyncio.Redis.from_url(settings.redis_url, socket_connect_timeout=2)


def notify_access_changed(user_id: int) -> None:
    """Вызывать ПОСЛЕ commit: права, доступ, смена или удаление сотрудника изменились."""
    try:
        sync_redis().publish(access_channel(user_id), "changed")
    except redis.RedisError as error:
        log.warning("Не удалось отправить живое обновление: %s", error)
