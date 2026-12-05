"""Чат чайханы с администратором программы (с фото) и уведомления всем чайханам."""
import base64

from conftest import new_client

from app.cli import commands

PNG = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 64).decode()


def signup(login):
    c = new_client()
    body = {"tenant_name": f"Чайхана {login}", "city": "Душанбе", "address": "ул. Рудаки 1", "owner_name": "Хозяин",
            "phone": "+992 92 111 22 33", "login": login, "password": "secret12"}
    assert c.post("/api/public/signup", json=body).status_code == 201
    return c


def test_chat_with_photo(owner, db):
    commands.make_admin(db, "owner")
    a, b = signup("chaia"), signup("chaib")
    tid_a = a.get("/api/auth/me").json()["tenant"]["id"]

    r = a.post("/api/chat", json={"text": "  Не печатается чек  "})
    assert r.status_code == 201 and r.json()["text"] == "Не печатается чек"
    photo_msg = a.post("/api/chat", json={"photo": PNG}).json()
    assert photo_msg["has_photo"] is True and photo_msg["text"] == ""
    assert a.post("/api/chat", json={"text": "   "}).status_code == 422
    assert a.get(f"/api/chat/{photo_msg['id']}/photo").status_code == 200
    assert b.get(f"/api/chat/{photo_msg['id']}/photo").status_code == 404  # чужое фото не открыть
    assert b.get("/api/chat").json() == []

    assert owner.get("/api/platform/messages/unread").json()["chat"] == 2
    th = owner.get("/api/platform/messages").json()
    assert len(th) == 1 and th[0]["tenant_id"] == tid_a and th[0]["unread"] == 2 and th[0]["last_photo"] is True
    msgs = owner.get(f"/api/platform/messages/{tid_a}").json()
    assert [m["text"] for m in msgs] == ["Не печатается чек", ""]  # старые сверху, как в мессенджере
    assert owner.get(f"/api/platform/messages/{tid_a}/photo/{photo_msg['id']}").status_code == 200
    assert owner.get("/api/platform/messages/unread").json()["chat"] == 0

    owner.post(f"/api/platform/messages/{tid_a}", json={"text": "Исправили"})
    u = a.get("/api/notifications/unread").json()
    assert (u["notices"], u["chat"]) == (0, 1)
    assert a.get("/api/chat").json()[-1]["from_admin"] is True
    assert a.get("/api/notifications/unread").json()["chat"] == 0


def test_notices(owner, db):
    commands.make_admin(db, "owner")
    a, b = signup("chaia"), signup("chaib")
    assert owner.post("/api/platform/notices", json={"text": "Новая функция: чат"}).json()["sent"] == 2
    u = a.get("/api/notifications/unread").json()
    assert (u["notices"], u["chat"]) == (1, 0)
    assert a.get("/api/notifications").json()[0]["text"] == "Новая функция: чат"
    assert a.get("/api/notifications/unread").json()["notices"] == 0
    assert a.get("/api/chat").json() == []  # уведомления не попадают в чат
    sent = owner.get("/api/platform/notices").json()
    assert sent[0]["sent"] == 2 and sent[0]["read"] == 1


def test_rights(owner, db):
    assert owner.get("/api/platform/messages").status_code == 403
    assert owner.post("/api/platform/notices", json={"text": "x"}).status_code == 403
    assert new_client().get("/api/chat").status_code == 401


def test_notice_with_photo_and_link(owner, db):
    commands.make_admin(db, "owner")
    a, b = signup("chaia"), signup("chaib")
    r = owner.post("/api/platform/notices", json={"text": "Скидка на кассовые принтеры", "photo": PNG, "link": "shop.tj/printer"})
    assert r.status_code == 201 and r.json()["sent"] == 2
    n = a.get("/api/notifications").json()[0]
    assert n["has_photo"] is True and n["link"] == "https://shop.tj/printer"
    assert a.get(f"/api/notifications/{n['id']}/photo").status_code == 200
    assert b.get(f"/api/notifications/{n['id']}/photo").status_code == 404  # чужое — через свой id
    sent = owner.get("/api/platform/notices").json()[0]
    assert sent["has_photo"] and sent["sent"] == 2
    assert owner.get(f"/api/platform/notices/{sent['id']}/photo").status_code == 200
    # только фото, без текста — можно; пустое — нельзя; кривая ссылка — понятная ошибка
    assert owner.post("/api/platform/notices", json={"photo": PNG}).status_code == 201
    assert owner.post("/api/platform/notices", json={"text": " "}).status_code == 422
    assert owner.post("/api/platform/notices", json={"text": "x", "link": "не ссылка"}).json()["code"] == "link_invalid"


def test_reminders(owner, db):
    from test_sales import setup_menu
    m = setup_menu(owner)  # зира почти закончилась
    owner.patch(f"/api/stock/products/{m['zira']}", json={"min_qty": "0.5"})
    kinds = {r["kind"] for r in owner.get("/api/notifications/reminders").json()}
    assert "low_stock" in kinds
    assert owner.get("/api/notifications/unread").json()["reminders"] >= 1
    cashier = new_client()
    owner.post("/api/users", json={"name": "Кассир", "login": "kassa1", "password": "pass123", "role": "user", "permissions": ["sales"]})
    cashier.post("/api/auth/login", json={"login": "kassa1", "password": "pass123"})
    assert cashier.get("/api/notifications/reminders").json() == []  # кассиру склад не напоминаем
    u = cashier.get("/api/notifications/unread").json()
    assert (u["notices"], u["chat"], u["reminders"], u["reminders_key"]) == (0, 0, 0, "")


def test_reminder_key_tracks_what_not_how_many(owner):
    """Другие товары закончились (а число то же) — 🔔 должна снова показать цифру; у товаров есть таджикские названия."""
    from app.modules.notifications.reminders import Reminder, key

    a = [Reminder(kind="low_stock", level="warn", n=1, names=["Рис"], link="/stock", key="1")]
    b = [Reminder(kind="low_stock", level="warn", n=1, names=["Мясо"], link="/stock", key="2")]
    assert key(a) != key(b)
    for r in owner.get("/api/notifications/reminders").json():
        assert "key" in r and "names_tj" in r


def test_low_stock_only_for_buyers_and_badge_cache(owner):
    from test_sales import make_user, setup_menu
    m = setup_menu(owner)
    owner.patch(f"/api/stock/products/{m['zira']}", json={"min_qty": "0.5"})
    helper = make_user(owner, "helper1", ["stock.move", "products.create", "sales"])
    assert all(r["kind"] != "low_stock" for r in helper.get("/api/notifications/reminders").json())
    buyer = make_user(owner, "buyer1", ["stock.prices"])
    assert any(r["kind"] == "low_stock" for r in buyer.get("/api/notifications/reminders").json())
    # цифра на 🔔 из кэша, но страница 🔔 обновляет его сразу
    before = owner.get("/api/notifications/unread").json()["reminders_key"]
    owner.patch(f"/api/stock/products/{m['zira']}", json={"min_qty": "0"})
    assert owner.get("/api/notifications/unread").json()["reminders_key"] == before  # минуту держим кэш
    owner.get("/api/notifications/reminders")
    assert owner.get("/api/notifications/unread").json()["reminders_key"] != before
