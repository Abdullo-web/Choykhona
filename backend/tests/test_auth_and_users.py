"""Проверки этапа 1: первый запуск, вход, защита от подбора, смена, права сотрудников, разделение чайхан."""
from datetime import timedelta

from conftest import new_client

from app.common.time import now_in
from app.core.permissions import PERMISSIONS, ROLES
from app.core.security import hash_password
from app.modules.tenants.models import Tenant
from app.modules.users.models import User


def make_user(owner, login="ali", role="user", **extra):
    r = owner.post("/api/users", json={"name": "Али", "login": login, "password": "pass123", "role": role, **extra})
    assert r.status_code == 201, r.text
    return r.json()


def login_as(login, password="pass123"):
    client = new_client()
    r = client.post("/api/auth/login", json={"login": login, "password": password})
    return client, r


def test_health():
    r = new_client().get("/api/health")
    assert r.json() == {"status": "ok", "database": "ok"}


def test_first_setup_only_once():
    client = new_client()
    assert client.get("/api/auth/setup-status").json() == {"needs_setup": True}
    r = client.post("/api/auth/setup", json={"name": "Хозяин", "login": "owner", "password": "secret1"})
    assert r.status_code == 201
    me = r.json()["user"]
    assert me["role"] == "owner" and me["permissions"] == PERMISSIONS
    assert client.get("/api/auth/setup-status").json() == {"needs_setup": False}
    again = new_client().post("/api/auth/setup", json={"name": "X", "login": "hacker", "password": "secret1"})
    assert again.status_code == 409


def test_session_cookie_is_http_only(owner):
    _, r = login_as("owner", "secret1")
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "max-age=2592000" in cookie


def test_login_case_insensitive_and_wrong_password(owner):
    assert login_as("OWNER", "secret1")[1].status_code == 200
    _, r = login_as("owner", "wrong!!")
    assert r.status_code == 401 and r.json()["code"] == "wrong_password"
    _, r = login_as("nobody", "wrong!!")
    assert r.status_code == 401 and r.json()["code"] == "wrong_password"


def test_brute_force_block_after_8_attempts(owner):
    for _ in range(8):
        assert login_as("owner", "wrong!!")[1].status_code == 401
    _, r = login_as("owner", "secret1")  # даже правильный пароль не пускает
    assert r.status_code == 429 and r.json()["code"] == "too_many_attempts"


def test_stranger_cannot_lock_out_owner(owner, db):
    """Неверные пароли с ЧУЖОГО адреса не закрывают вход хозяину с его адреса."""
    from app.modules.journal.models import WRONG_PASSWORD, LoginLog

    for _ in range(8):
        db.add(LoginLog(login="owner", result=WRONG_PASSWORD, ip="6.6.6.6", device=""))
    db.commit()
    assert login_as("owner", "secret1")[1].status_code == 200


def test_many_logins_from_one_address_blocked(owner):
    """Перебор многих логинов с одного адреса: после 30 неверных попыток — пауза."""
    for i in range(30):
        assert login_as(f"user{i}", "wrong!!")[1].status_code == 401
    _, r = login_as("owner", "secret1")
    assert r.status_code == 429 and r.json()["code"] == "too_many_attempts"


def test_weak_password_rejected(owner):
    r = owner.post("/api/users", json={"name": "Али", "login": "ali", "password": "123456", "role": "user"})
    assert r.status_code == 422 and r.json()["code"] == "password_weak"
    r = owner.post("/api/users", json={"name": "Али", "login": "ali", "password": "ALI123x", "role": "user"})
    assert r.status_code == 201
    r = owner.post("/api/users", json={"name": "Вали", "login": "vali77", "password": "Vali77", "role": "user"})
    assert r.status_code == 422 and r.json()["code"] == "password_same_as_login"


def test_writes_require_json(owner):
    r = owner.post("/api/auth/login", data={"login": "owner", "password": "secret1"})
    assert r.status_code == 415 and r.json()["code"] == "json_required"


def test_role_fills_permissions_and_custom_mark(owner):
    u = make_user(owner, role="manager")
    assert u["permissions"] == [p for p in PERMISSIONS if p in ROLES["manager"]] and not u["is_custom"]
    u = make_user(owner, login="vali", role="manager", permissions=ROLES["manager"][:-1])
    assert u["is_custom"] and len(u["permissions"]) == len(ROLES["manager"]) - 1


def test_invalid_login_and_short_password(owner):
    r = owner.post("/api/users", json={"name": "A", "login": "a!", "password": "pass123", "role": "user"})
    assert r.status_code == 422
    r = owner.post("/api/users", json={"name": "A", "login": "Ҷамшед", "password": "12345", "role": "user"})
    assert r.status_code == 422
    assert make_user(owner, login="Ҷамшед")["login"] == "Ҷамшед"  # таджикские буквы можно
    r = owner.post("/api/users", json={"name": "B", "login": "ҷАМШЕД", "password": "pass123", "role": "user"})
    assert r.status_code == 409 and r.json()["code"] == "login_taken"


def test_server_checks_permissions(owner):
    make_user(owner)  # роль «Пользователь» — нет права «Сотрудники»
    client, r = login_as("ali")
    assert r.status_code == 200
    assert client.get("/api/users").status_code == 403
    assert client.get("/api/journal/logins?date_from=2026-01-01&date_to=2026-12-31").status_code == 403


def test_cannot_grant_what_you_dont_have(owner):
    perms = [p for p in PERMISSIONS if p != "journal"]
    make_user(owner, login="admin1", role="admin", permissions=perms)
    admin, _ = login_as("admin1")
    r = admin.post("/api/users", json={"name": "B", "login": "bob", "password": "pass123", "role": "user",
                                       "permissions": ["sales", "journal"]})
    assert r.status_code == 403 and r.json()["code"] == "cannot_grant"
    r = admin.post("/api/users", json={"name": "B", "login": "bob", "password": "pass123", "role": "owner"})
    assert r.status_code == 403
    assert admin.post("/api/users", json={"name": "B", "login": "bob", "password": "pass123",
                                          "role": "user"}).status_code == 201


def test_admin_cannot_touch_owner(owner):
    make_user(owner, login="admin1", role="admin")
    admin, _ = login_as("admin1")
    owner_id = owner.get("/api/auth/me").json()["user"]["id"]
    assert admin.patch(f"/api/users/{owner_id}", json={"is_active": False}).status_code == 403
    assert admin.delete(f"/api/users/{owner_id}").status_code == 403


def test_cannot_demote_or_delete_self_and_last_owner(owner):
    me = owner.get("/api/auth/me").json()["user"]
    r = owner.patch(f"/api/users/{me['id']}", json={"role": "admin"})
    assert r.status_code == 403 and r.json()["code"] == "cannot_change_self"
    assert owner.patch(f"/api/users/{me['id']}", json={"is_active": False}).status_code == 403
    assert owner.delete(f"/api/users/{me['id']}").status_code == 403
    assert owner.patch(f"/api/users/{me['id']}", json={"name": "Новое имя"}).status_code == 200
    make_user(owner, login="admin1", role="admin", shift_start="00:00", shift_end="23:59")
    admin, _ = login_as("admin1")
    admin_id = admin.get("/api/auth/me").json()["user"]["id"]
    r = admin.patch(f"/api/users/{admin_id}", json={"shift_start": None, "shift_end": None})
    assert r.status_code == 403  # снять себе смену нельзя
    second = make_user(owner, login="owner2", role="owner")
    owner2, _ = login_as("owner2")
    owner2.delete(f"/api/users/{me['id']}")  # второй владелец удаляет первого — можно
    r = owner2.patch(f"/api/users/{second['id']}", json={"role": "admin"})
    assert r.status_code in (403, 409)


def test_disable_and_soft_delete_kick_out_immediately(owner):
    u = make_user(owner)
    client, _ = login_as("ali")
    assert client.get("/api/auth/me").status_code == 200
    owner.patch(f"/api/users/{u['id']}", json={"is_active": False})
    r = client.get("/api/auth/me")
    assert r.status_code == 401 and r.json()["code"] == "access_disabled"
    assert login_as("ali")[1].json()["code"] == "access_disabled"
    owner.patch(f"/api/users/{u['id']}", json={"is_active": True})
    assert owner.delete(f"/api/users/{u['id']}").status_code == 204
    assert login_as("ali")[1].status_code == 401
    assert all(x["id"] != u["id"] for x in owner.get("/api/users").json())
    make_user(owner)  # логин удалённого можно использовать снова


def test_live_permission_update(owner):
    u = make_user(owner)
    client, _ = login_as("ali")
    owner.patch(f"/api/users/{u['id']}", json={"permissions": ["sales", "users"]})
    me = client.get("/api/auth/me").json()["user"]
    assert me["permissions"] == ["users", "sales"] and me["is_custom"]
    assert client.get("/api/users").status_code == 200


def test_shift(owner):
    now = now_in("Asia/Dushanbe")
    start, end = (now + timedelta(hours=2)).strftime("%H:%M"), (now + timedelta(hours=4)).strftime("%H:%M")
    make_user(owner, shift_start=start, shift_end=end)
    _, r = login_as("ali")
    assert r.status_code == 403 and r.json()["code"] == "outside_shift"
    # Смена через полночь, сейчас внутри неё
    start, end = (now - timedelta(hours=1)).strftime("%H:%M"), (now - timedelta(hours=2)).strftime("%H:%M")
    make_user(owner, login="night", shift_start=start, shift_end=end)
    assert login_as("night")[1].status_code == 200


def test_change_password_logs_out_other_devices(owner):
    other, _ = login_as("owner", "secret1")
    r = owner.post("/api/auth/change-password", json={"current_password": "bad", "new_password": "newpass1"})
    assert r.status_code == 400
    r = owner.post("/api/auth/change-password", json={"current_password": "secret1", "new_password": "newpass1"})
    assert r.status_code == 204
    assert owner.get("/api/auth/me").status_code == 200  # это устройство остаётся
    assert other.get("/api/auth/me").status_code == 401  # другое выходит
    assert login_as("owner", "newpass1")[1].status_code == 200


def test_login_journal(owner):
    login_as("owner", "wrong!!")
    make_user(owner)
    login_as("ali")
    today = now_in("Asia/Dushanbe").date().isoformat()
    rows = owner.get(f"/api/journal/logins?date_from={today}&date_to={today}").json()
    results = [r["result"] for r in rows]
    assert results.count("login") == 2 and "wrong_password" in results
    assert rows[0]["user_name"] == "Али" and rows[0]["device"]


def test_tenants_are_isolated(owner, db):
    other = Tenant(name="Другая чайхана")
    db.add(other)
    db.flush()
    stranger = User(tenant_id=other.id, name="Чужой", login="stranger", login_lower="stranger",
                    password_hash=hash_password("pass123"), role="owner", permissions=PERMISSIONS)
    db.add(stranger)
    db.commit()
    assert all(u["login"] != "stranger" for u in owner.get("/api/users").json())
    assert owner.patch(f"/api/users/{stranger.id}", json={"name": "x"}).status_code == 404
    assert owner.delete(f"/api/users/{stranger.id}").status_code == 404
    client, _ = login_as("stranger")
    assert len(client.get("/api/users").json()) == 1
