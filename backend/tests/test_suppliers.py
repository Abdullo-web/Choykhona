"""Проверки этапа 6: поставщики, приход сразу / в долг / частично, долг и «с какого числа», оплата, история, цены."""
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


def supplier(client, name="мясник Ҷамшед"):
    r = client.post("/api/suppliers", json={"name": name, "phone": "+992900000001"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def product(client, name="Баранина"):
    return client.post("/api/stock/products", json={"name_ru": name, "name_tj": name, "unit": "kg"}).json()["id"]


def buy(client, pid, sid, qty="10", price=11000, mode="debt", **extra):
    r = client.post("/api/stock/moves", json={"type": "in", "product_id": pid, "qty": qty, "unit_price": price,
                                              "supplier_id": sid, "pay_mode": mode, **extra})
    assert r.status_code == 201, r.text
    return r.json()


def info(client, sid):
    return client.get(f"/api/suppliers/{sid}").json()


def money_today(client):
    d = today().isoformat()
    return client.get(f"/api/money?date_from={d}&date_to={d}").json()["items"]


def test_pay_modes_and_debt(owner):
    sid, pid = supplier(owner), product(owner)
    buy(owner, pid, sid, mode="now", method="alif")  # 1 100 — сразу
    buy(owner, pid, sid, mode="debt")  # 1 100 — в долг
    m = buy(owner, pid, sid, mode="partial", paid_now=55000)  # отдали 550, в долг 550
    assert m["supplier_name"] == "мясник Ҷамшед" and m["paid_now"] == 55000
    s = info(owner, sid)["supplier"]
    assert s["debt"] == 165000 and s["debt_since"] == today().isoformat()
    expenses = sorted(r["amount"] for r in money_today(owner))
    assert expenses == [55000, 110000]  # в расходы ушло только то, что отдали
    assert all(r["category_ru"] == "Закупка продуктов" for r in money_today(owner))
    assert "мясник Ҷамшед" in money_today(owner)[0]["comment"]
    listing = owner.get("/api/suppliers").json()
    assert listing["total_debt"] == 165000 and listing["suppliers"][0]["last_purchase"] == today().isoformat()


def test_partial_cannot_exceed_total(owner):
    sid, pid = supplier(owner), product(owner)
    r = owner.post("/api/stock/moves", json={"type": "in", "product_id": pid, "qty": "1", "unit_price": 100,
                                             "supplier_id": sid, "pay_mode": "partial", "paid_now": 101})
    assert r.status_code == 422 and r.json()["code"] == "paid_now_invalid"


def test_debt_since_is_oldest_unpaid(owner):
    sid, pid = supplier(owner), product(owner)
    d1, d2 = today() - timedelta(days=5), today() - timedelta(days=2)
    buy(owner, pid, sid, qty="1", price=100000, date=d1.isoformat())  # 1 000 в долг
    buy(owner, pid, sid, qty="1", price=50000, date=d2.isoformat())  # 500 в долг
    assert info(owner, sid)["supplier"]["debt_since"] == d1.isoformat()
    r = owner.post(f"/api/suppliers/{sid}/payments", json={"amount": 100000, "method": "cash"})
    assert r.status_code == 201
    s = r.json()
    assert s["debt"] == 50000 and s["debt_since"] == d2.isoformat()  # первая закупка погашена


def test_payment_writes_expense_and_cannot_exceed_debt(owner):
    sid, pid = supplier(owner), product(owner)
    buy(owner, pid, sid, qty="1", price=40000)
    r = owner.post(f"/api/suppliers/{sid}/payments", json={"amount": 40001})
    assert r.status_code == 422 and r.json()["code"] == "payment_exceeds_debt" and r.json()["debt"] == 40000
    owner.post(f"/api/suppliers/{sid}/payments", json={"amount": 40000, "method": "km"})
    rec = money_today(owner)[0]
    assert rec["amount"] == 40000 and rec["method"] == "km" and rec["source"] == "supplier"
    assert rec["comment"] == "Оплата долга: мясник Ҷамшед" and rec["can_delete"] is False
    r = owner.delete(f"/api/money/{rec['id']}")
    assert r.status_code == 409 and r.json()["code"] == "linked_to_supplier"
    assert info(owner, sid)["supplier"]["debt"] == 0 and info(owner, sid)["supplier"]["debt_since"] is None


def test_delete_payment_restores_debt(owner):
    sid, pid = supplier(owner), product(owner)
    buy(owner, pid, sid, qty="1", price=40000)
    owner.post(f"/api/suppliers/{sid}/payments", json={"amount": 15000})
    payment = next(h for h in info(owner, sid)["history"] if h["kind"] == "payment")
    assert payment["can_delete"]
    assert owner.delete(f"/api/suppliers/payments/{payment['id']}").status_code == 204
    assert info(owner, sid)["supplier"]["debt"] == 40000
    assert money_today(owner) == []


def test_delete_purchase_removes_debt(owner):
    sid, pid = supplier(owner), product(owner)
    m = buy(owner, pid, sid, mode="partial", paid_now=30000)
    assert owner.delete(f"/api/stock/moves/{m['id']}").status_code == 204
    assert info(owner, sid)["supplier"]["debt"] == 0
    assert money_today(owner) == []


def test_history_and_prices(owner):
    sid, pid = supplier(owner), product(owner)
    buy(owner, pid, sid, qty="10", price=10800, date=(today() - timedelta(days=5)).isoformat())
    buy(owner, pid, sid, qty="10", price=11000)
    owner.post(f"/api/suppliers/{sid}/payments", json={"amount": 40000})
    data = info(owner, sid)
    assert [h["kind"] for h in data["history"]] == ["payment", "purchase", "purchase"]
    assert data["history"][1]["title"] == "Баранина 10 кг"
    assert [p["unit_price"] for p in data["prices"][0]["points"]] == [11000, 10800]


def test_hidden_supplier_and_names_only(owner):
    sid = supplier(owner)
    supplier(owner, "Бозори Шоҳмансур")
    helper = make_user(owner, "helper", ["stock.move"])
    assert [s["name"] for s in helper.get("/api/suppliers/names").json()] == ["Бозори Шоҳмансур", "мясник Ҷамшед"]
    assert helper.get("/api/suppliers").status_code == 403  # без права — только имена
    assert helper.get(f"/api/suppliers/{sid}").status_code == 403
    owner.patch(f"/api/suppliers/{sid}", json={"is_active": False})
    assert [s["name"] for s in helper.get("/api/suppliers/names").json()] == ["Бозори Шоҳмансур"]
    pid = product(owner)
    r = owner.post("/api/stock/moves", json={"type": "in", "product_id": pid, "qty": "1", "unit_price": 1,
                                             "supplier_id": sid})
    assert r.status_code == 422 and r.json()["code"] == "supplier_invalid"


def test_supplier_isolation(owner, db):
    from app.modules.suppliers.models import Supplier
    from app.modules.tenants.models import Tenant
    other = Tenant(name="Другая")
    db.add(other)
    db.flush()
    db.add(Supplier(tenant_id=other.id, name="Чужой"))
    db.commit()
    assert owner.get("/api/suppliers").json()["suppliers"] == []
    assert owner.get("/api/suppliers/1").status_code == 404
