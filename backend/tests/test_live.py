"""Проверки этапа 13: WebSocket — без входа не пускает, с чужого сайта не пускает,
присылает «access_changed», когда владелец меняет права или отключает сотрудника."""
import pytest
from conftest import new_client
from starlette.websockets import WebSocketDisconnect


def make_cashier(owner):
    user = owner.post("/api/users", json={"name": "Кассир", "login": "cashier", "password": "pass123", "role": "user"}).json()
    client = new_client()
    client.post("/api/auth/login", json={"login": "cashier", "password": "pass123"})
    return user, client


def test_ws_requires_login():
    with pytest.raises(WebSocketDisconnect) as info, new_client().websocket_connect("/api/ws"):
        pass
    assert info.value.code == 4401


def test_ws_rejects_foreign_origin(owner):
    with pytest.raises(WebSocketDisconnect) as info, \
            owner.websocket_connect("/api/ws", headers={"origin": "https://evil.example"}):
        pass
    assert info.value.code == 4403


def test_ws_pushes_access_changed(owner):
    user, cashier = make_cashier(owner)
    with cashier.websocket_connect("/api/ws") as ws:
        ws.send_text("ping")
        owner.patch(f"/api/users/{user['id']}", json={"permissions": ["sales"]})
        assert ws.receive_json() == {"type": "access_changed"}
        owner.patch(f"/api/users/{user['id']}", json={"is_active": False})
        assert ws.receive_json() == {"type": "access_changed"}
    assert cashier.get("/api/auth/me").json()["code"] == "access_disabled"


def test_unchanged_save_sends_nothing(owner, _fake_redis):
    user, _ = make_cashier(owner)
    pubsub = _fake_redis.pubsub()
    pubsub.subscribe(f"access:{user['id']}")
    pubsub.get_message(timeout=0.1)  # подтверждение подписки
    owner.patch(f"/api/users/{user['id']}", json={"name": "Кассир"})  # ничего не поменялось
    assert pubsub.get_message(timeout=0.2) is None
    owner.delete(f"/api/users/{user['id']}")
    assert pubsub.get_message(timeout=0.5)["data"] == b"changed"
