"""Проверки этапа 10: отчёт за период — итоги, по дням, способы, категории, сотрудники, блюда, часы, дни недели, склад."""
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


def cat(client, name):
    return next(c["id"] for c in client.get("/api/categories").json() if c["name_ru"] == name)


def report(client, d1, d2):
    return client.get(f"/api/reports?date_from={d1.isoformat()}&date_to={d2.isoformat()}")


def test_full_report(owner):
    yesterday = today() - timedelta(days=1)
    owner.post("/api/money", json={"type": "expense", "amount": 30000, "category_id": cat(owner, "Аренда"),
                                   "method": "cash", "date": yesterday.isoformat()})
    owner.post("/api/money", json={"type": "income", "amount": 150000, "category_id": cat(owner, "Банкеты и тои"), "method": "dc"})
    rice = owner.post("/api/stock/products", json={"name_ru": "Рис", "name_tj": "Биринҷ", "unit": "kg"}).json()["id"]
    owner.post("/api/stock/moves", json={"type": "in", "product_id": rice, "qty": "10", "unit_price": 2800})
    owner.post("/api/stock/moves", json={"type": "writeoff", "product_id": rice, "qty": "0.5", "comment": "испортилось"})
    plov = owner.post("/api/menu/dishes", json={"name_ru": "Оши палов", "name_tj": "Оши палав", "section": "plov",
                                                "price": 3000, "half_price": 1800,
                                                "recipe": [{"product_id": rice, "qty": "0.2"}]}).json()["id"]
    gid = owner.post("/api/guests", json={"name": "Рустам"}).json()["id"]
    owner.post("/api/sales", json={"lines": [{"dish_id": plov, "qty": 2}, {"dish_id": plov, "half": True, "qty": 1}],
                                   "kind": "paid", "method": "cash"})  # 78 сом.
    owner.post("/api/sales", json={"lines": [{"dish_id": plov, "qty": 1}], "kind": "credit", "guest_id": gid})  # 30 в долг
    owner.post("/api/sales", json={"lines": [{"dish_id": plov, "qty": 1}], "kind": "staff"})  # обед персонала

    r = report(owner, yesterday, today())
    assert r.status_code == 200, r.text
    rep = r.json()
    t = rep["totals"]
    assert (t["income"], t["income_count"], t["expense"], t["expense_count"]) == (157800, 2, 30000, 1)
    assert t["profit"] == 127800 and t["checks"] == 2 and t["avg_check"] == (7800 + 3000) // 2
    assert t["stock_value"] == round((10 - 0.5 - 0.5 - 0.2 - 0.2) * 2800)  # 8,6 кг × 28
    assert [(d["income"], d["expense"]) for d in rep["days"]] == [(0, 30000), (157800, 0)]
    assert rep["days"][0]["profit"] == -30000
    assert {m["key"]: m["amount"] for m in rep["methods"]} == {"dc": 150000, "cash": 7800}
    assert rep["income_categories"][0]["name_ru"] == "Банкеты и тои" and rep["income_categories"][0]["share"] == 95.1
    assert rep["expense_categories"] == [{"key": rep["expense_categories"][0]["key"], "name_ru": "Аренда",
                                          "name_tj": "Иҷора", "amount": 30000, "share": 100.0}]
    assert rep["staff"] == [{"name": "Хозяин", "income": 157800, "expense": 30000}]
    # блюда: 2 + ½ + 1 (в долг) = 3,5 порции; выручка 108; себестоимость 3,5 × 0,2 × 28 = 19,60
    assert rep["dishes"] == [{"name_ru": "Оши палов", "name_tj": "Оши палав", "portions": 3.5,
                              "revenue": 10800, "profit": 10800 - 1960}]
    assert rep["sold_on_credit"] == 3000
    assert rep["staff_lunch"] == {"count": 1, "cost": 560}
    assert sum(h["checks"] for h in rep["hours"]) == 2 and all(h["top"] for h in rep["hours"])
    assert {w["weekday"] for w in rep["weekdays"]} == {yesterday.weekday(), today().weekday()}
    assert sum(w["avg_checks"] for w in rep["weekdays"]) == 2.0
    assert rep["stock"] == [{"name_ru": "Рис", "name_tj": "Биринҷ", "unit": "kg",
                             "bought": 10.0, "used": 0.9, "written_off": 0.5}]


def test_period_and_permissions(owner):
    assert report(owner, today(), today() - timedelta(days=1)).json()["code"] == "period_invalid"
    assert report(owner, today() - timedelta(days=400), today()).status_code == 422
    accountant = make_user(owner, "acc", ["reports"])
    assert report(accountant, today(), today()).json()["totals"]["stock_value"] is None  # без права «цены»
    cashier = make_user(owner, "cashier", ["money.create"])
    assert report(cashier, today(), today()).status_code == 403
