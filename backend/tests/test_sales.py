"""Проверки этапа 8: продажа, списание по рецептам, ½, комбо, нехватка, обед персонала, в долг, оплата гостя,
удаление продажи, права, склад и деньги."""
from conftest import new_client

from app.common.time import now_in


def today():
    return now_in("Asia/Dushanbe").date().isoformat()


def make_user(owner, login, permissions):
    r = owner.post("/api/users", json={"name": login.title(), "login": login, "password": "pass123",
                                       "role": "user", "permissions": permissions})
    assert r.status_code == 201, r.text
    client = new_client()
    client.post("/api/auth/login", json={"login": login, "password": "pass123"})
    return client


def product(client, name, price_som, stock_qty):
    pid = client.post("/api/stock/products", json={"name_ru": name, "name_tj": name, "unit": "kg"}).json()["id"]
    client.post("/api/stock/moves", json={"type": "in", "product_id": pid, "qty": stock_qty, "unit_price": price_som * 100})
    return pid


def setup_menu(owner):
    rice = product(owner, "Рис", 28, "10")
    beef = product(owner, "Говядина", 105, "10")
    zira = product(owner, "Зира", 120, "0.002")  # почти нет — будет нехватка
    tea_leaf = product(owner, "Чай", 18, "5")
    plov = owner.post("/api/menu/dishes", json={
        "name_ru": "Оши палов", "name_tj": "Оши палав", "section": "plov", "price": 3000, "half_price": 1800,
        "recipe": [{"product_id": rice, "qty": "0.18"}, {"product_id": beef, "qty": "0.13"},
                   {"product_id": zira, "qty": "0.001"}]}).json()
    tea = owner.post("/api/menu/dishes", json={
        "name_ru": "Чай", "name_tj": "Чой", "section": "tea", "price": 600,
        "recipe": [{"product_id": tea_leaf, "qty": "0.05"}]}).json()
    lunch = owner.post("/api/menu/dishes", json={
        "name_ru": "Бизнес-ланч", "name_tj": "Бизнес-ланч", "section": "combo", "price": 3200,
        "combo": [{"dish_id": plov["id"], "qty": 1}, {"dish_id": tea["id"], "qty": 1}]}).json()
    return {"rice": rice, "beef": beef, "zira": zira, "tea_leaf": tea_leaf,
            "plov": plov["id"], "tea": tea["id"], "lunch": lunch["id"]}


def remaining(client, pid):
    return next(p["remaining"] for p in client.get("/api/stock/products?include_hidden=true").json()["products"] if p["id"] == pid)


def sell(client, lines, **extra):
    return client.post("/api/sales", json={"lines": lines, "kind": "paid", "method": "cash", **extra})


def money_today(client):
    return client.get(f"/api/money?date_from={today()}&date_to={today()}").json()


def test_sale_writes_off_and_records_revenue(owner):
    m = setup_menu(owner)
    r = sell(owner, [{"dish_id": m["plov"], "qty": 2}, {"dish_id": m["plov"], "half": True, "qty": 1}])
    assert r.status_code == 201, r.text
    sale = r.json()["sale"]
    assert sale["total"] == 3000 * 2 + 1800 and sale["kind"] == "paid"
    # 2,5 порции: рис 0,45 кг, говядина 0,325 кг
    assert remaining(owner, m["rice"]) == 9.55 and remaining(owner, m["beef"]) == 9.675
    # себестоимость на момент продажи: 2,5 × (0,18×28 + 0,13×105 + 0,001×120) = 2,5 × 18,81 = 47,03
    assert sale["cost"] == 4703
    rec = money_today(owner)["items"][0]
    assert rec["amount"] == 7800 and rec["category_ru"] == "Выручка зала" and rec["source"] == "sale"
    assert rec["comment"] == "Продажа: Оши палов ×2, Оши палов ½ ×1" and rec["can_delete"] is False


def test_shortage_sale_still_goes_through(owner):
    m = setup_menu(owner)
    r = sell(owner, [{"dish_id": m["plov"], "qty": 3}])  # зиры нужно 0,003, есть 0,002
    assert r.status_code == 201
    assert r.json()["shortage"] == [{"name_ru": "Зира", "name_tj": "Зира", "unit": "kg", "needed": 0.003, "written": 0.002}]
    assert remaining(owner, m["zira"]) == 0.0


def test_combo_writes_off_parts(owner):
    m = setup_menu(owner)
    sell(owner, [{"dish_id": m["lunch"], "qty": 2}])
    assert remaining(owner, m["tea_leaf"]) == 4.9 and remaining(owner, m["rice"]) == 9.64
    r = sell(owner, [{"dish_id": m["lunch"], "half": True, "qty": 1}])
    assert r.status_code == 422 and r.json()["code"] == "half_not_allowed"


def test_staff_lunch_no_money(owner):
    m = setup_menu(owner)
    r = owner.post("/api/sales", json={"lines": [{"dish_id": m["tea"], "qty": 3}], "kind": "staff"})
    assert r.status_code == 201 and r.json()["sale"]["kind"] == "staff"
    assert money_today(owner)["items"] == []
    assert remaining(owner, m["tea_leaf"]) == 4.85


def test_credit_sale_and_guest_payment(owner):
    m = setup_menu(owner)
    guest = owner.post("/api/guests", json={"name": "Рустам", "phone": "+992921112233"}).json()
    r = owner.post("/api/sales", json={"lines": [{"dish_id": m["plov"], "qty": 4}], "kind": "credit",
                                       "guest_id": guest["id"], "comment": "стол у окна"})
    assert r.status_code == 201 and r.json()["sale"]["guest_name"] == "Рустам"
    assert money_today(owner)["items"] == []  # в кассу не попало
    listing = owner.get("/api/guests").json()
    assert listing["total_debt"] == 12000 and listing["guests"][0]["debt_since"] == today()
    r = owner.post(f"/api/guests/{guest['id']}/payments", json={"amount": 12001})
    assert r.status_code == 422 and r.json()["code"] == "payment_exceeds_debt"
    r = owner.post(f"/api/guests/{guest['id']}/payments", json={"amount": 5000, "method": "alif"})
    assert r.json()["debt"] == 7000
    rec = money_today(owner)["items"][0]
    assert rec["amount"] == 5000 and rec["category_ru"] == "Выручка зала" and rec["source"] == "guest"
    history = owner.get(f"/api/guests/{guest['id']}").json()["history"]
    assert [h["kind"] for h in history] == ["payment", "sale"] and history[1]["lines_ru"] == "Оши палов ×4"
    owner.delete(f"/api/guests/payments/{history[0]['id']}")
    assert owner.get(f"/api/guests/{guest['id']}").json()["guest"]["debt"] == 12000


def test_credit_needs_permission(owner):
    m = setup_menu(owner)
    guest = owner.post("/api/guests", json={"name": "Рустам"}).json()
    seller = make_user(owner, "seller", ["sales"])
    r = seller.post("/api/sales", json={"lines": [{"dish_id": m["tea"], "qty": 1}], "kind": "credit", "guest_id": guest["id"]})
    assert r.status_code == 403
    assert seller.get("/api/guests").status_code == 403


def test_delete_sale_returns_everything(owner):
    m = setup_menu(owner)
    sale = sell(owner, [{"dish_id": m["plov"], "qty": 2}]).json()["sale"]
    detail = owner.get(f"/api/sales/{sale['id']}").json()
    assert {w["name_ru"]: w["qty"] for w in detail["written_off"]} == {"Рис": 0.36, "Говядина": 0.26, "Зира": 0.002}
    assert owner.delete(f"/api/sales/{sale['id']}").status_code == 204
    assert remaining(owner, m["rice"]) == 10.0 and remaining(owner, m["zira"]) == 0.002
    assert money_today(owner)["items"] == []


def test_stock_moves_show_sales_as_one_row(owner):
    m = setup_menu(owner)
    sell(owner, [{"dish_id": m["plov"], "qty": 1}])
    sell(owner, [{"dish_id": m["tea"], "qty": 2}])
    data = owner.get(f"/api/stock/moves?date_from={today()}&date_to={today()}").json()
    assert all(mv["type"] != "sale" for mv in data["moves"])
    day = data["sales_days"][0]
    assert day["sales_count"] == 2 and {p["name_ru"] for p in day["products"]} == {"Рис", "Говядина", "Зира", "Чай"}
    sale_move = next(mv for mv in owner.get(f"/api/stock/products/{m['rice']}").json()["history"] if mv["type"] == "sale")
    r = owner.delete(f"/api/stock/moves/{sale_move['id']}")
    assert r.status_code == 409 and r.json()["code"] == "sale_move"


def test_sold_dish_is_hidden_on_delete(owner):
    m = setup_menu(owner)
    sell(owner, [{"dish_id": m["tea"], "qty": 1}])
    owner.delete(f"/api/menu/dishes/{m['lunch']}")  # комбо не продавали — удалится
    assert owner.delete(f"/api/menu/dishes/{m['tea']}").json() == {"result": "hidden"}
    r = sell(owner, [{"dish_id": m["tea"], "qty": 1}])
    assert r.status_code == 422 and r.json()["code"] == "dish_invalid"


def test_own_sales_only_without_view_all(owner):
    m = setup_menu(owner)
    sell(owner, [{"dish_id": m["tea"], "qty": 1}])
    seller = make_user(owner, "seller", ["sales", "money.delete"])
    mine = sell(seller, [{"dish_id": m["tea"], "qty": 2}]).json()["sale"]
    assert [s["id"] for s in seller.get("/api/sales").json()] == [mine["id"]]
    assert len(owner.get("/api/sales").json()) == 2
    assert mine["cost"] is None  # без права «цены»
    others = owner.get("/api/sales").json()[1]["id"]
    assert seller.delete(f"/api/sales/{others}").status_code == 404
    assert seller.delete(f"/api/sales/{mine['id']}").status_code == 204


def test_discount_when_guest_is_short(owner):
    """Гостю не хватило: по меню 66, взяли 60 — в «Деньги» 60, скидка 6 с причиной видна в чеке и в «Деньгах»."""
    m = setup_menu(owner)
    lines = [{"dish_id": m["plov"], "qty": 2}, {"dish_id": m["tea"], "qty": 1}]  # 60 + 6
    assert sell(owner, lines, received=6000).json()["code"] == "discount_reason_required"
    r = sell(owner, lines, received=6000, discount_reason="постоянный клиент")
    assert r.status_code == 201, r.text
    sale = r.json()["sale"]
    assert (sale["total"], sale["discount"], sale["discount_reason"]) == (6000, 600, "постоянный клиент")
    assert sum(l["line_total"] for l in sale["lines"]) == 6600  # строки — по меню
    rec = money_today(owner)["items"][0]
    assert rec["amount"] == 6000 and rec["comment"].startswith("скидка 6 сом.: постоянный клиент")
    # дал больше (сдача) — это не скидка
    assert sell(owner, lines, received=10000).json()["sale"]["discount"] == 0
    # скидка только у «оплатили сразу»
    assert owner.post("/api/sales", json={"lines": lines, "kind": "staff", "received": 0}).status_code == 422
    rep = owner.get(f"/api/reports?date_from={today()}&date_to={today()}").json()["totals"]
    assert rep["income"] == 6000 + 6600  # в отчёте — сколько реально взяли
