"""WebSocket /api/ws: телефон сотрудника держит связь, сервер присылает {"type": "access_changed"},
когда владелец меняет его права, отключает или удаляет. Сайт сразу обновляет кнопки (или выходит)."""
import asyncio
import contextlib
from urllib.parse import urlparse

import redis
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.common import live as bus
from app.config import settings
from app.core.dependencies import user_from_token
from app.database import get_db

router = APIRouter(tags=["Живые обновления"])


def _origin_ok(websocket: WebSocket) -> bool:
    """Подключаться можно только с нашего сайта (защита от чужих страниц)."""
    origin = websocket.headers.get("origin")
    if not origin:
        return True
    return urlparse(origin).netloc == websocket.headers.get("host") or origin in settings.cors_origin_list


@router.websocket("/api/ws")
async def live_updates(websocket: WebSocket, db: Session = Depends(get_db)):
    if not _origin_ok(websocket):
        await websocket.close(code=4403)
        return
    try:
        user = user_from_token(db, websocket.cookies.get(settings.cookie_name, ""))
        user_id = user.id
    except AppError:
        await websocket.close(code=4401)
        return
    finally:
        db.close()  # соединение с базой не держим, пока открыт WebSocket

    # Сначала подписываемся, потом принимаем соединение — так ни один сигнал не потеряется.
    client = bus.async_redis()
    pubsub = client.pubsub()
    try:
        await pubsub.subscribe(bus.access_channel(user_id))
    except redis.RedisError:
        await websocket.close(code=1011)  # Redis недоступен — сайт будет проверять сам, по таймеру
        await client.aclose()
        return
    await websocket.accept()

    async def forward():
        async for message in pubsub.listen():
            if message["type"] == "message":
                await websocket.send_json({"type": "access_changed"})

    async def receive():  # сайт присылает «ping», а когда закрывается — выходим
        with contextlib.suppress(WebSocketDisconnect):
            while True:
                await websocket.receive_text()

    tasks = [asyncio.create_task(forward()), asyncio.create_task(receive())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            task.cancel()
        with contextlib.suppress(Exception):
            await pubsub.unsubscribe()
            await pubsub.aclose()
            await client.aclose()
