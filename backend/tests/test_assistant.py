"""Проверки этапа 11: Помощник — список покупок на завтра (расход, загруженность, запас, округление) и советы."""
from datetime import UTC, datetime, timedelta

from conftest import new_client

from app.common.time import now_in
from app.modules.menu.models import Dish
from app.modules.sales.models import Sale


def today():
    return now_in("Asia/Dushanbe").date()


def make_user(owner, login, permissions):
    r = owner.post("/api/users", json={"name": login.title(), "login": login, "password": "pass123",
                                       "role": "user", "permissions": permissions})
    assert r.status_code == 201, r.text
    client = new_client()
    client.post("/api/auth/login", json={"login": login, "password": "pass123"})
    return client


def product(client, name, unit="kg", min_qty="0", qty=None, price=None, **extra):
    pid = client.post("/api/stock/products", json={"name_ru": name, "name_tj": name, "unit": unit,
                                                   "min_qty": min_qty}).json()["id"]
    if qty:
        client.post("/api/stock/moves", json={"type": "in", "product_id": pid, "qty": qty, "unit_price": price, **extra})
    return pid


def test_buy_plan_formula_and_rounding(owner):
    rice = product(owner, "Рис", min_qty="10", qty="10.5", price=2800)
    owner.post("/api/stock/moves", json={"type": "out", "product_id": rice, "qty": "7"})  # 1 кг в день за неделю
    eggs = product(owner, "Яйцо", unit="pcs", min_qty="30", qty="12", price=180)
    product(owner, "Соль", min_qty="1", qty="5", price=200)  # хватает — в список не попадёт
    plan = owner.get("/api/assistant").json()["plan"]
    assert plan["tomorrow"] == (today() + timedelta(days=1)).isoformat() and plan["load_percent"] == 0
    rows = {r["name_ru"]: r for r in plan["rows"]}
    # рис: 1 × 1 × 1,2 + 10 − 3,5 = 7,7 кг; на сумму 7,7 × 28 = 215,60
    assert rows["Рис"]["buy"] == 7.7 and rows["Рис"]["daily"] == 1.0 and rows["Рис"]["approx_sum"] == 21560
    assert rows["Яйцо"]["buy"] == 18.0  # штуки — до целых
    assert "Соль" not in rows and plan["total"] == 21560 + 18 * 180
    assert eggs  # noqa


def test_tomorrow_load_is_limited(owner, db):
    me = owner.get("/api/auth/me").json()["user"]
    tomorrow = today() + timedelta(days=1)
    for i in range(1, 29):
        day = today() - timedelta(days=i)
        for _ in range(3 if day.weekday() == tomorrow.weekday() else 1):
            db.add(Sale(tenant_id=1, date=day, author_id=me["id"], kind="paid", method="cash", total=100, cost=0, comment=""))
    db.commit()
    assert owner.get("/api/assistant").json()["plan"]["load_percent"] == 60  # больше +60% не бывает


def test_tips(owner, db):
    beef = product(owner, "Говядина", qty="10", price=10500)
    leaf = product(owner, "Чай", qty="5", price=1800)
    katyk = product(owner, "Катык")  # ни разу не покупали
    make = lambda **b: owner.post("/api/menu/dishes", json={"name_tj": b["name_ru"], **b}).json()["id"]  # noqa: E731
    make(name_ru="Кавурдок", section="hot", price=2400, recipe=[{"product_id": beef, "qty": "0.25"}])  # в убытке
    make(name_ru="Шурбо", section="soups", price=1500, recipe=[{"product_id": beef, "qty": "0.12"}])  # 16% — поднять
    tea = make(name_ru="Чай зелёный", section="tea", price=600, recipe=[{"product_id": leaf, "qty": "0.05"}])  # 85%
    make(name_ru="Курутоб", section="hot", price=2500, recipe=[{"product_id": katyk, "qty": "0.3"}])
    make(name_ru="Лагман", section="soups", price=2500)  # нет рецепта
    old = make(name_ru="Тухмбирён", section="hot", price=1200, recipe=[{"product_id": leaf, "qty": "0.01"}])
    db.get(Dish, old).created_at = datetime.now(UTC) - timedelta(days=40)
    db.commit()
    owner.post("/api/sales", json={"lines": [{"dish_id": tea, "qty": 6}], "kind": "paid", "method": "cash"})
    owner.post("/api/stock/moves", json={"type": "writeoff", "product_id": beef, "qty": "0.8"})
    s1 = owner.post("/api/suppliers", json={"name": "мясник Ҷамшед"}).json()["id"]
    s2 = owner.post("/api/suppliers", json={"name": "мясник Далер"}).json()["id"]
    for sid, price in ((s1, 10500), (s2, 11200)):
        owner.post("/api/stock/moves", json={"type": "in", "product_id": beef, "qty": "1", "unit_price": price,
                                             "supplier_id": sid, "pay_mode": "debt"})
    gid = owner.post("/api/guests", json={"name": "Рустам"}).json()["id"]
    owner.post("/api/sales", json={"lines": [{"dish_id": tea, "qty": 4}], "kind": "credit", "guest_id": gid})

    tips = {t["kind"]: t["data"] for t in owner.get("/api/assistant").json()["tips"]}
    assert tips["loss"]["dishes"][0]["name_ru"] == "Кавурдок"
    # Шурбо: себестоимость 0,12 × 112 = 13,44 → для 40% прибыли цена 13,44 / 0,6 = 22,40 → 23 сом.
    assert tips["raise_price"]["dishes"][0] == {"name_ru": "Шурбо", "name_tj": "Шурбо", "pct": 10, "price": 1500, "suggested": 2300}
    assert tips["offer_more"]["dishes"][0]["name_ru"] == "Чай зелёный" and tips["offer_more"]["dishes"][0]["sold"] == 10
    assert [d["name_ru"] for d in tips["not_sold"]["dishes"]] == ["Тухмбирён"]
    assert [d["name_ru"] for d in tips["no_recipe"]["dishes"]] == ["Лагман"]
    assert tips["most_spoiled"]["name_ru"] == "Говядина"
    assert tips["peak_hour"]["checks"] == 2
    assert [p["name_ru"] for p in tips["no_purchase_price"]["products"]] == ["Катык"]
    assert tips["cheaper"]["items"][0]["cheap"] == "мясник Ҷамшед" and tips["cheaper"]["items"][0]["pct"] == 7
    assert tips["guests_owe"]["total"] == 2400 and tips["guests_owe"]["name"] == "Рустам"
    assert tips["supplier_debts"]["total"] == 21700 and tips["supplier_debts"]["name"] == "мясник Далер"


def test_permissions(owner):
    helper = make_user(owner, "helper", ["stock.move"])
    data = helper.get("/api/assistant").json()
    assert data["tips"] is None and data["plan"]["total"] is None  # без «Отчётов» и «цен»
    seller = make_user(owner, "seller", ["sales"])
    assert seller.get("/api/assistant").status_code == 403
