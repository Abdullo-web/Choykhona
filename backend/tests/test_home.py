"""Проверки этапа 9: Главная — блоки по правам, итоги дня, балансы, долги, сроки, «заканчивается», операции."""
from datetime import timedelta

from conftest import new_client

from app.common.time import now_in


def today():
    return now_in("Asia/Dushanbe").date()


def make_user(owner, login, permissions):
    r = owner.post("/api/users", json={"name": login.title(), "login": login, "password": "pass123",
                                       "role": "user", "permissions": permissions})
    assert r.status_code == 201, r.text
    client = new_client()
    client.post("/api/auth/login", json={"login": login, "password": "pass123"})
    return client


def category_id(client, name):
    return next(c["id"] for c in client.get("/api/categories").json() if c["name_ru"] == name)


def test_owner_sees_everything(owner):
    owner.post("/api/money", json={"type": "income", "amount": 486000, "category_id": category_id(owner, "Выручка зала"), "method": "cash"})
    owner.post("/api/money", json={"type": "expense", "amount": 124550, "category_id": category_id(owner, "Электричество"), "method": "km"})
    rice = owner.post("/api/stock/products", json={"name_ru": "Рис", "name_tj": "Рис", "unit": "kg", "min_qty": "10"}).json()["id"]
    owner.post("/api/stock/moves", json={"type": "in", "product_id": rice, "qty": "3.5", "unit_price": 2800})
    beef = owner.post("/api/stock/products", json={"name_ru": "Говядина", "name_tj": "Гов", "unit": "kg", "shelf_days": 3}).json()["id"]
    owner.post("/api/stock/moves", json={"type": "in", "product_id": beef, "qty": "4.2", "unit_price": 10500,
                                         "date": (today() - timedelta(days=3)).isoformat()})
    sid = owner.post("/api/suppliers", json={"name": "мясник"}).json()["id"]
    owner.post("/api/stock/moves", json={"type": "in", "product_id": beef, "qty": "1", "unit_price": 28000,
                                         "supplier_id": sid, "pay_mode": "debt"})
    gid = owner.post("/api/guests", json={"name": "Рустам"}).json()["id"]
    dish = owner.post("/api/menu/dishes", json={"name_ru": "Чай", "name_tj": "Чой", "section": "tea", "price": 4150}).json()["id"]
    owner.post("/api/sales", json={"lines": [{"dish_id": dish, "qty": 1}], "kind": "credit", "guest_id": gid})

    h = owner.get("/api/home").json()
    # приход риса записан без «Оплачено из кассы» — расхода по нему нет
    assert h["today"] == {"income": 486000, "expense": 124550, "profit": 486000 - 124550}
    assert {b["method"]: b["amount"] for b in h["balances"]} == {"alif": 0, "dc": 0, "km": -124550}  # смена не открыта
    assert h["supplier_debt"] == 28000 and h["guest_debt"] == 4150
    assert [p["name_ru"] for p in h["low_stock"]] == ["Рис"]
    beef_batch = next(e for e in h["expiring"] if e["name_ru"] == "Говядина")
    assert beef_batch == {"product_id": beef, "name_ru": "Говядина", "name_tj": "Гов", "unit": "kg",
                          "qty_left": 4.2, "bought_days_ago": 3, "days_left": 0}  # использовать сегодня
    assert len(h["recent"]) == 2 and h["recent_is_mine"] is False  # долги в кассу не попадают


def test_simple_staff_sees_only_own_today(owner):
    owner.post("/api/money", json={"type": "income", "amount": 1000, "category_id": category_id(owner, "Выручка зала"), "method": "cash"})
    cashier = make_user(owner, "cashier", ["money.create", "sales"])
    cashier.post("/api/money", json={"type": "expense", "amount": 4800, "category_id": category_id(cashier, "Ремонт и посуда"), "method": "cash"})
    h = cashier.get("/api/home").json()
    assert h["today"] is None and h["balances"] is None and h["supplier_debt"] is None and h["guest_debt"] is None
    assert h["expiring"] is None and h["low_stock"] is None
    assert [r["amount"] for r in h["recent"]] == [4800] and h["recent_is_mine"] is True


def test_seller_without_money_sees_no_records(owner):
    seller = make_user(owner, "seller", ["sales"])
    h = seller.get("/api/home").json()
    assert h["recent"] is None and h["today"] is None


def test_first_steps(owner):
    """«Первые шаги» новой чайханы: галочки ставятся сами, когда шаг сделан; всё сделано — блока нет."""
    from test_sales import make_user, sell, setup_menu

    s = owner.get("/api/home").json()["setup"]
    assert s == {"dishes": False, "stock": False, "staff": False, "shift": False, "sale": False}
    m = setup_menu(owner)  # блюда + приход товара
    make_user(owner, "kassa", ["sales"])
    s = owner.get("/api/home").json()["setup"]
    assert s["dishes"] and s["stock"] and s["staff"] and not s["shift"] and not s["sale"]
    owner.post("/api/shifts/open", json={"opening": 0})
    sell(owner, [{"dish_id": m["plov"], "qty": 1}])
    assert owner.get("/api/home").json()["setup"] is None
    assert make_user(owner, "kassa2", ["sales"]).get("/api/home").json()["setup"] is None  # кассиру не показываем
