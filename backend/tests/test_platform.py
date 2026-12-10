"""Подписка и панель хозяина программы: срок, напоминание, закрытие входа, продление, отключение, права."""
from datetime import date, timedelta

from conftest import new_client
from sqlalchemy import select

from app.cli import commands
from app.common.time import now_in
from app.modules.platform.service import add_months
from app.modules.tenants.models import Tenant


def today():
    return now_in("Asia/Dushanbe").date()


def admin(owner, db):
    commands.make_admin(db, "owner")
    return owner


def test_only_platform_admin(owner, db):
    assert owner.get("/api/platform/tenants").status_code == 403  # обычный владелец не видит чужие чайханы
    assert owner.get("/api/auth/me").json()["platform_admin"] is False
    admin(owner, db)
    assert owner.get("/api/auth/me").json()["platform_admin"] is True
    assert owner.get("/api/platform/tenants").json() == []  # своя служебная «чайхана» хозяина программы не видна


def test_create_extend_and_expire(owner, db):
    admin(owner, db)
    r = owner.post("/api/platform/tenants", json={"name": "Чайхана Сафар", "owner_name": "Сафар", "login": "safar",
                                                   "password": "secret12", "paid_until": (today() + timedelta(days=2)).isoformat()})
    assert r.status_code == 201, r.text
    tenant = r.json()
    assert tenant["days_left"] == 2 and tenant["owner_login"] == "safar"
    assert owner.post("/api/platform/tenants", json={"name": "X", "owner_name": "X", "login": "SAFAR",
                                                      "password": "secret12"}).json()["code"] == "login_taken"
    safar = new_client()
    assert safar.post("/api/auth/login", json={"login": "safar", "password": "secret12"}).status_code == 200
    me = safar.get("/api/auth/me").json()
    assert me["tenant"]["days_left"] == 2 and me["platform_admin"] is False  # сайт покажет напоминание
    assert len(safar.get("/api/categories").json()) == 19

    # срок кончился вчера — сразу выкидывает и не пускает
    owner.patch(f"/api/platform/tenants/{tenant['id']}", json={"paid_until": (today() - timedelta(days=1)).isoformat()})
    assert safar.get("/api/categories").json()["code"] == "subscription_expired"
    r = new_client().post("/api/auth/login", json={"login": "safar", "password": "secret12"})
    assert r.status_code == 403 and r.json()["code"] == "subscription_expired"

    # продлили на месяц — от сегодняшнего дня (срок уже прошёл)
    row = owner.post(f"/api/platform/tenants/{tenant['id']}/extend", json={"months": 1}).json()
    assert row["paid_until"] == add_months(today() - timedelta(days=1), 1).isoformat() and row["days_left"] >= 27
    assert new_client().post("/api/auth/login", json={"login": "safar", "password": "secret12"}).status_code == 200
    # ещё раз — от конца оплаченного срока
    again = owner.post(f"/api/platform/tenants/{tenant['id']}/extend", json={"months": 12}).json()
    assert again["paid_until"] == add_months(date.fromisoformat(row["paid_until"]), 12).isoformat()

    # отключили — не входит; бессрочно — снова без срока
    owner.patch(f"/api/platform/tenants/{tenant['id']}", json={"is_active": False})
    assert new_client().post("/api/auth/login", json={"login": "safar", "password": "secret12"}).json()["code"] == "tenant_disabled"
    row = owner.patch(f"/api/platform/tenants/{tenant['id']}", json={"is_active": True, "no_limit": True}).json()
    assert row["paid_until"] is None and row["is_active"]


def test_admin_not_locked_out(owner, db):
    admin(owner, db)
    me = owner.get("/api/auth/me").json()
    mine = me["tenant"]["id"]
    assert owner.patch(f"/api/platform/tenants/{mine}", json={"is_active": False}).json()["code"] == "cannot_disable_own"
    # своя подписка кончилась — хозяин программы всё равно входит (иначе не сможет продлить)
    tenant = db.get(Tenant, mine)
    tenant.paid_until = today() - timedelta(days=5)
    db.commit()
    assert owner.get("/api/platform/tenants").status_code == 200


def test_add_months():
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2026, 11, 30), 3) == date(2027, 2, 28)
    assert add_months(date(2026, 5, 15), 12) == date(2027, 5, 15)


def test_signup_from_site(owner, db):
    admin(owner, db)
    guest = new_client()
    info = guest.get("/api/public/info").json()
    assert info["trial_months"] == 3 and info["signup_open"] is True
    body = {"tenant_name": "Чайхана Навруз", "city": "Худжанд", "address": "ул. Ленина 5", "owner_name": "Бахтиёр",
            "phone": "+992 92 111 22 33", "login": "navruz", "password": "secret12"}
    r = guest.post("/api/public/signup", json=body)
    assert r.status_code == 201, r.text
    me = r.json()
    assert me["tenant"]["name"] == "Чайхана Навруз" and me["platform_admin"] is False
    assert me["tenant"]["paid_until"] is None  # пока программа бесплатная — без срока
    assert me["tenant"]["verify_status"] == "draft"
    assert guest.get("/api/categories").json()["code"] == "verification_pending"  # до проверки — только «Подтверждение» и чат
    assert guest.post("/api/public/signup", json=body).json()["code"] == "login_taken"

    row = next(r for r in owner.get("/api/platform/tenants").json() if r["name"] == "Чайхана Навруз")
    assert row["city"] == "Худжанд" and row["address"] == "ул. Ленина 5" and row["phone"] == "+992 92 111 22 33"
    assert row["source"] == "signup" and row["status"] == "unlimited" and row["owner_login"] == "navruz"
    ov = owner.get("/api/platform/overview").json()
    assert ov["signups_7d"] == 1 and ov["recent"][0]["name"] == "Чайхана Навруз"

    # регистрацию можно закрыть
    s = owner.get("/api/platform/settings").json()
    owner.put("/api/platform/settings", json={**s, "signup_open": False, "price_month": 20000, "whatsapp": "+992900000000"})
    assert new_client().get("/api/public/info").json()["price_month"] == 20000
    r = new_client().post("/api/public/signup", json={**body, "login": "other1"})
    assert r.status_code == 403 and r.json()["code"] == "signup_closed"


def test_payments_and_reset_password(owner, db):
    admin(owner, db)
    t = owner.post("/api/platform/tenants", json={"name": "Чайхана Сафар", "owner_name": "Сафар", "login": "safar",
                                                   "password": "secret12", "city": "Душанбе",
                                                   "paid_until": (today() + timedelta(days=10)).isoformat()}).json()
    assert t["status"] == "trial"
    row = owner.post(f"/api/platform/tenants/{t['id']}/payments", json={"months": 3, "amount": 60000, "method": "alif"}).json()
    assert row["status"] == "paid" and row["paid_total"] == 60000
    assert row["paid_until"] == add_months(today() + timedelta(days=10), 3).isoformat()  # от конца оплаченного срока
    pays = owner.get("/api/platform/payments").json()
    assert pays[0]["tenant_name"] == "Чайхана Сафар" and pays[0]["months"] == 3
    assert owner.get("/api/platform/overview").json()["income_month"] == 60000
    owner.patch(f"/api/platform/tenants/{t['id']}", json={"address": "Рудаки 10", "note": "платит в начале месяца"})
    assert owner.get("/api/platform/tenants").json()[0]["note"] == "платит в начале месяца"

    safar = new_client()
    safar.post("/api/auth/login", json={"login": "safar", "password": "secret12"})
    assert owner.post(f"/api/platform/tenants/{t['id']}/reset-password", json={"password": "newpass1"}).status_code == 204
    assert safar.get("/api/auth/me").status_code == 401  # старый вход закрыт
    assert new_client().post("/api/auth/login", json={"login": "safar", "password": "newpass1"}).status_code == 200
    assert owner.delete(f"/api/platform/payments/{pays[0]['id']}").status_code == 204
    assert safar.get("/api/platform/overview").status_code in (401, 403)


def test_phone_must_be_a_phone(owner, db):
    admin(owner, db)
    body = {"tenant_name": "Чайхана Тест", "owner_name": "Али", "login": "alitest", "password": "secret12",
            "city": "Душанбе", "address": "ул. Рудаки 12"}
    for bad in ("frjv", "12345", "+992 abc 11 22", "1" * 20):
        r = new_client().post("/api/public/signup", json={**body, "phone": bad})
        assert r.status_code == 422 and r.json()["code"] == "phone_invalid", bad
    assert new_client().post("/api/public/signup", json={**body, "phone": ""}).json()["code"] == "phone_required"
    assert new_client().post("/api/public/signup", json={**body, "phone": "+992", "tenant_name": "x"}).status_code == 422
    r = new_client().post("/api/public/signup", json={**body, "phone": "+992 (93) 555-44-33"})
    assert r.status_code == 201
    row = owner.get("/api/platform/tenants").json()[0]
    assert row["phone"] == "+992 (93) 555-44-33" and row["status"] == "unlimited" and row["paid_total"] == 0
    assert owner.patch(f"/api/platform/tenants/{row['id']}", json={"phone": "abc"}).json()["code"] == "phone_invalid"


def test_signup_fields_checked_one_by_one(owner, db):
    admin(owner, db)
    good = {"tenant_name": "Чайхана Бахор", "city": "Бохтар", "address": "ул. Вахдат 7", "owner_name": "Карим",
            "phone": "+992 90 123 45 67", "whatsapp": "", "login": "bahor", "password": "secret12"}
    cases = [("city", "", "city_required"), ("city", "123", "city_invalid"), ("address", "frjv", "address_invalid"),
             ("address", "12345", "address_invalid"), ("owner_name", "a1", "person_name_invalid"),
             ("whatsapp", "abc", "whatsapp_invalid"), ("phone", "frjv", "phone_invalid"), ("login", "a b", "login_invalid"),
             ("city", "@@ab!!", "city_invalid"), ("tenant_name", "!!!!", "tenant_name_required"),
             ("tenant_name", "Чайхана <b>", "tenant_name_invalid"), ("password", "123456", "password_weak"),
             ("password", "111111", "password_weak")]
    for field, value, code in cases:
        r = new_client().post("/api/public/signup", json={**good, field: value})
        assert r.status_code == 422 and r.json()["code"] == code and field in r.json()["fields"], (field, r.json())
    r = new_client().post("/api/public/signup", json={**good, "login": "bahor12", "password": "BAHOR12"})
    assert r.status_code == 422 and r.json()["code"] == "password_same_as_login"
    assert new_client().post("/api/public/signup", json=good).status_code == 201
    row = owner.get("/api/platform/tenants").json()[0]
    assert row["whatsapp"] == "+992 90 123 45 67"  # WhatsApp пустой — берём телефон


def test_staff_and_delete(owner, db, monkeypatch):
    import app.worker

    backups = []
    monkeypatch.setattr(app.worker, "backup_database", lambda: backups.append(1) or "/backups/test.dump")
    admin(owner, db)
    t = owner.post("/api/platform/tenants", json={"name": "Чайхана Удалить", "owner_name": "Сафар", "login": "safar",
                                                   "password": "secret12"}).json()
    safar = new_client()
    safar.post("/api/auth/login", json={"login": "safar", "password": "secret12"})
    safar.post("/api/users", json={"name": "Кассир", "login": "kassa1", "password": "pass123", "role": "user", "permissions": ["sales"]})
    rows = owner.get(f"/api/platform/tenants/{t['id']}/staff").json()
    assert [r["login"] for r in rows] == ["safar", "kassa1"] and rows[0]["last_login_at"] is not None
    kassa = rows[1]
    rows = owner.patch(f"/api/platform/tenants/{t['id']}/staff/{kassa['id']}", json={"is_active": False, "password": "newpass1"}).json()
    assert rows[1]["is_active"] is False
    assert new_client().post("/api/auth/login", json={"login": "kassa1", "password": "newpass1"}).json()["code"] == "access_disabled"
    mine = owner.get("/api/auth/me").json()["tenant"]["id"]
    assert owner.get(f"/api/platform/tenants/{mine}/staff").json()["code"] == "cannot_touch_own"

    # у чайханы есть всё: продажа (и заказ на кухне), смена, бронь с предоплатой, чат — удаление не должно споткнуться
    from datetime import datetime, timedelta, timezone

    dish = safar.post("/api/menu/dishes", json={"name_ru": "Плов", "name_tj": "Палав", "section": "plov", "price": 3000}).json()
    safar.post("/api/shifts/open", json={"opening": 1000})
    assert safar.post("/api/sales", json={"lines": [{"dish_id": dish["id"], "qty": 1}], "kind": "paid", "method": "cash"}).status_code == 201
    at = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    assert safar.post("/api/reservations", json={"name": "Гость", "starts_at": at, "prepay": 1000, "prepay_method": "cash"}).status_code == 201
    assert safar.post("/api/chat", json={"text": "салом"}).status_code == 201

    # удалить: нужно вписать название; потом чайханы и её логинов нет
    assert owner.post(f"/api/platform/tenants/{t['id']}/delete", json={"confirm_name": "не то"}).json()["code"] == "confirm_name_mismatch"
    assert owner.post(f"/api/platform/tenants/{t['id']}/delete", json={"confirm_name": "чайхана удалить"}).status_code == 204
    assert backups == [1]  # сначала резервная копия
    assert owner.get("/api/platform/tenants").json() == []
    assert new_client().post("/api/auth/login", json={"login": "safar", "password": "secret12"}).json()["code"] == "wrong_password"
    assert owner.post(f"/api/platform/tenants/{mine}/delete", json={"confirm_name": "x"}).json()["code"] == "cannot_touch_own"



def test_access_reminder_before_end(owner, db):
    t = db.scalar(select(Tenant))
    assert all(r["kind"] != "access_until" for r in owner.get("/api/notifications/reminders").json())  # без срока — молчим
    t.paid_until = today() + timedelta(days=3)
    db.commit()
    r = next(r for r in owner.get("/api/notifications/reminders").json() if r["kind"] == "access_until")
    assert r["n"] == 3


def test_support_login(owner, db):
    admin(owner, db)
    guest = new_client()
    body = {"tenant_name": "Чайхана Помощь", "city": "Душанбе", "address": "ул. Рудаки 12", "owner_name": "Бахтиёр",
            "phone": "+992 92 111 22 33", "login": "help1", "password": "secret12"}
    r = guest.post("/api/public/signup", json=body)
    assert r.status_code == 201, r.text
    tid = r.json()["tenant"]["id"]
    owner.post(f"/api/platform/verification/{tid}/approve", json={})
    me = owner.post(f"/api/platform/tenants/{tid}/support-login", json={}).json()
    assert me["tenant"]["id"] == tid and me["user"]["login"] == "help1" and me["support_by"]
    assert owner.get("/api/auth/me").json()["support_by"]  # вошли в чайхану «для помощи»
    log = owner.get("/api/journal/actions?date_from=2000-01-01&date_to=2100-01-01").json()
    assert any(a["kind"] == "support_login" for a in log)  # чайхана видит это в своём журнале
    back = owner.post("/api/auth/support-exit", json={}).json()
    assert back["platform_admin"] is True and back["support_by"] is None
    assert guest.post("/api/auth/support-exit", json={}).status_code == 403  # сам владелец «выйти из помощи» не может



def test_verification_flow(owner, db):
    import base64
    png = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 64).decode()
    admin(owner, db)
    guest = new_client()
    body = {"tenant_name": "Чайхана Проверка", "city": "Худжанд", "address": "ул. Ленина 5", "owner_name": "Бахтиёр",
            "phone": "+992 92 111 22 33", "login": "verif1", "password": "secret12"}
    tid = guest.post("/api/public/signup", json=body).json()["tenant"]["id"]
    assert guest.post("/api/verification", json={"photos": [], "phone": "+992 92 111 22 33"}).json()["code"] == "photos_required"
    v = guest.post("/api/verification", json={"photos": [png, png], "phone": "+992 92 111 22 33", "whatsapp": "+992 93 000 00 00",
                                               "comment": "чайхана у базара"}).json()
    assert v["status"] == "pending" and v["photos"] == 2
    assert guest.get("/api/verification/photos/0").status_code == 200
    assert guest.post("/api/chat", json={"text": "Когда проверите?"}).status_code == 201  # чат с администратором открыт
    assert owner.get("/api/platform/messages/unread").json()["pending_tenants"] == 1
    row = next(r for r in owner.get("/api/platform/tenants").json() if r["id"] == tid)
    assert row["verify_status"] == "pending"
    assert owner.get(f"/api/platform/verification/{tid}/photos/1").status_code == 200
    rej = owner.post(f"/api/platform/verification/{tid}/reject", json={"note": "Фото нечёткое"}).json()
    assert rej["status"] == "rejected"
    assert guest.get("/api/verification").json()["note"] == "Фото нечёткое"
    assert guest.delete("/api/verification/photos/0").json()["photos"] == 1  # после отказа можно заменить фото
    guest.post("/api/verification", json={"photos": [png], "phone": "+992 92 111 22 33"})
    ok = owner.post(f"/api/platform/verification/{tid}/approve", json={}).json()
    assert ok["status"] == "approved"
    me = guest.get("/api/auth/me").json()
    assert me["tenant"]["verify_status"] == "approved" and me["tenant"]["paid_until"] == add_months(today(), 3).isoformat()
    assert guest.get("/api/categories").status_code == 200  # программа открыта
    assert "подтверждена" in guest.get("/api/notifications").json()[0]["text"]


def test_overview_todo(owner, db):
    """«Обзор» — дела на сегодня: проверить новую, позвонить (кончается / кончилась), давно нет продаж."""
    from datetime import date, datetime, timedelta, timezone

    from app.modules.tenants.models import Tenant

    admin(owner, db)
    def make(name, **fields):
        r = owner.post("/api/platform/tenants", json={"name": name, "owner_name": "X", "login": name.lower(),
                                                       "password": "secret12"})
        assert r.status_code == 201, r.text
        t = db.get(Tenant, r.json()["id"])
        for k, v in fields.items():
            setattr(t, k, v)
        db.commit()
        return t.id

    today = date.today()
    soon = make("Soon", paid_until=today + timedelta(days=2))
    gone = make("Gone", paid_until=today - timedelta(days=4))
    idle = make("Idle", created_at=datetime.now(timezone.utc) - timedelta(days=9), paid_until=None)
    wait = make("Wait", verify_status="pending")
    todo = owner.get("/api/platform/overview").json()["todo"]
    kinds = [(x["kind"], x["tenant_id"]) for x in todo]
    assert kinds[0] == ("verify", wait) and ("soon", soon) in kinds and ("expired", gone) in kinds
    assert ("inactive", idle) in kinds and next(x for x in todo if x["tenant_id"] == idle)["n"] >= 9
    assert ("soon", wait) not in kinds  # на проверке — сначала проверить
