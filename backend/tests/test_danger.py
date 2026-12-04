"""Опасные действия: причина обязательна, PIN владельца (если задан), причина в журнале."""
from conftest import new_client
from fastapi.testclient import TestClient

from app.main import app
from test_sales import make_user, sell, setup_menu


def bare(client):
    """Тот же вход, но без причины по умолчанию."""
    c = TestClient(app)
    c.cookies = client.cookies
    return c


def test_reason_pin_and_journal(owner):
    m = setup_menu(owner)
    sale_id = sell(owner, [{"dish_id": m["plov"], "qty": 1}]).json()["sale"]["id"]
    r = bare(owner).delete(f"/api/sales/{sale_id}")
    assert r.status_code == 422 and r.json()["code"] == "reason_required"

    # PIN ставит только владелец и только со своим паролем
    assert owner.put("/api/auth/owner-pin", json={"current_password": "wrong", "pin": "1234"}).json()["code"] == "wrong_current_password"
    assert owner.put("/api/auth/owner-pin", json={"current_password": "secret1", "pin": "12a4"}).status_code == 422
    assert owner.put("/api/auth/owner-pin", json={"current_password": "secret1", "pin": "4321"}).status_code == 204
    assert owner.get("/api/auth/me").json()["tenant"]["has_owner_pin"] is True
    admin = make_user(owner, "boss2", ["sales"])
    assert admin.put("/api/auth/owner-pin", json={"current_password": "pass123", "pin": "1111"}).status_code == 403

    assert owner.delete(f"/api/sales/{sale_id}").json()["code"] == "owner_pin_required"
    assert owner.delete(f"/api/sales/{sale_id}", headers={"X-Owner-Pin": "0000"}).json()["code"] == "owner_pin_wrong"
    r = owner.delete(f"/api/sales/{sale_id}", headers={"X-Owner-Pin": "4321", "X-Reason": "%D0%BE%D1%88%D0%B8%D0%B1%D0%BA%D0%B0"})
    assert r.status_code == 204, r.text
    log = owner.get("/api/journal/actions?date_from=2000-01-01&date_to=2100-01-01").json()
    deleted = next(a for a in log if a["kind"] == "sale_delete")
    assert deleted["data"]["reason"] == "ошибка"

    # 5 неверных PIN — пауза
    sid = sell(owner, [{"dish_id": m["plov"], "qty": 1}]).json()["sale"]["id"]
    for _ in range(5):
        owner.delete(f"/api/sales/{sid}", headers={"X-Owner-Pin": "9999"})
    assert owner.delete(f"/api/sales/{sid}", headers={"X-Owner-Pin": "4321"}).json()["code"] == "owner_pin_locked"

    # PIN можно убрать
    assert owner.put("/api/auth/owner-pin", json={"current_password": "secret1", "pin": None}).status_code == 204
    assert owner.get("/api/auth/me").json()["tenant"]["has_owner_pin"] is False


def test_my_logins_and_logout_all(owner):
    from conftest import new_client
    other = new_client()
    assert other.post("/api/auth/login", json={"login": "owner", "password": "secret1"}).status_code == 200
    new_client().post("/api/auth/login", json={"login": "owner", "password": "bad-pass"})
    rows = owner.get("/api/auth/my-logins").json()
    assert {r["result"] for r in rows} >= {"login", "wrong_password"}
    assert owner.post("/api/auth/logout-all", json={}).status_code == 204
    assert other.get("/api/auth/me").status_code == 401  # другой телефон выкинуло
    assert owner.get("/api/auth/me").status_code == 200  # этот остался
