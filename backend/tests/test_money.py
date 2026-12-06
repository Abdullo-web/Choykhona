"""Проверки этапа 4: категории, деньги, права «видеть все», «задним числом», «удалять», балансы."""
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


def category_id(client, name_ru):
    return next(c["id"] for c in client.get("/api/categories").json() if c["name_ru"] == name_ru)


def add(client, type_="expense", amount=19550, category="Электричество", method="km", **extra):
    body = {"type": type_, "amount": amount, "category_id": category_id(client, category), "method": method, **extra}
    return client.post("/api/money", json=body)


def period(client, date_from=None, date_to=None, **params):
    d1, d2 = (date_from or today()).isoformat(), (date_to or today()).isoformat()
    query = "&".join([f"date_from={d1}", f"date_to={d2}"] + [f"{k}={v}" for k, v in params.items()])
    return client.get(f"/api/money?{query}")


def test_default_categories_order_and_system(owner):
    cats = owner.get("/api/categories").json()
    income = [c["name_ru"] for c in cats if c["type"] == "income"]
    expense = [c["name_ru"] for c in cats if c["type"] == "expense"]
    assert income == ["Выручка зала", "Доставка и навынос", "Банкеты и тои", "Прочий доход"]
    assert len(expense) == 15 and expense[0] == "Закупка продуктов"
    assert expense[-2:] == ["Прочие коммунальные", "Прочий расход"]
    purchase = next(c for c in cats if c["code"] == "purchase")
    assert purchase["is_system"]
    r = owner.patch(f"/api/categories/{purchase['id']}", json={"is_hidden": True})
    assert r.status_code == 409 and r.json()["code"] == "system_category"


def test_new_category_goes_before_other_and_hide(owner):
    r = owner.post("/api/categories", json={"type": "expense", "name_ru": "Реклама", "name_tj": "Реклама"})
    assert r.status_code == 201
    expense = [c["name_ru"] for c in owner.get("/api/categories").json() if c["type"] == "expense"]
    assert expense[-3:] == ["Реклама", "Прочие коммунальные", "Прочий расход"]
    owner.patch(f"/api/categories/{r.json()['id']}", json={"is_hidden": True})
    assert "Реклама" not in [c["name_ru"] for c in owner.get("/api/categories").json()]
    assert "Реклама" in [c["name_ru"] for c in owner.get("/api/categories?include_hidden=true").json()]
    hidden_id = r.json()["id"]
    r = owner.post("/api/money", json={"type": "expense", "amount": 100, "category_id": hidden_id, "method": "cash"})
    assert r.status_code == 422 and r.json()["code"] == "category_invalid"


def test_categories_need_permission(owner):
    cashier = make_user(owner, "cashier", ["money.create"])
    assert cashier.get("/api/categories").status_code == 200  # список нужен в окне «Расход»
    r = cashier.post("/api/categories", json={"type": "income", "name_ru": "X", "name_tj": "X"})
    assert r.status_code == 403


def test_create_and_totals(owner):
    assert add(owner).status_code == 201
    r = add(owner, type_="income", amount=150000, category="Банкеты и тои", method="dc", comment=" той 30.11 ")
    assert r.json()["comment"] == "той 30.11" and r.json()["author_name"] == "Хозяин"
    data = period(owner).json()
    assert data["totals"] == {"income": 150000, "expense": 19550, "income_count": 1, "expense_count": 1}
    assert len(period(owner, type="income").json()["items"]) == 1


def test_category_type_must_match(owner):
    r = add(owner, type_="income", category="Электричество")
    assert r.status_code == 422 and r.json()["code"] == "category_invalid"
    assert add(owner, amount=0).status_code == 422


def test_without_view_all_sees_only_own(owner):
    add(owner, amount=50000)
    cashier = make_user(owner, "cashier", ["money.create"])
    add(cashier, type_="income", amount=6600, category="Выручка зала", method="cash")
    mine = period(cashier).json()
    assert [i["amount"] for i in mine["items"]] == [6600] and mine["totals"] is None
    assert len(period(owner).json()["items"]) == 2


def test_backdate_rules(owner):
    yesterday = today() - timedelta(days=1)
    cashier = make_user(owner, "cashier", ["money.create", "money.delete"])
    r = add(cashier, date=yesterday.isoformat())
    assert r.status_code == 403 and r.json()["code"] == "backdate_forbidden"
    assert add(owner, date=(today() + timedelta(days=1)).isoformat()).json()["code"] == "future_date"
    old = add(owner, date=yesterday.isoformat()).json()
    assert old["date"] == yesterday.isoformat()
    # Кассир с «Удалять», но без «Задним числом» не может удалить вчерашнюю запись — даже свою.
    owner.patch("/api/users/2", json={"permissions": ["money.create", "money.delete", "money.view_all"]})
    row = next(i for i in period(cashier, yesterday).json()["items"] if i["id"] == old["id"])
    assert row["can_delete"] is False
    assert cashier.delete(f"/api/money/{old['id']}").status_code == 403
    assert owner.delete(f"/api/money/{old['id']}").status_code == 204


def test_delete_permissions(owner):
    rec = add(owner).json()
    cashier = make_user(owner, "cashier", ["money.create"])
    assert cashier.delete(f"/api/money/{rec['id']}").status_code == 403  # нет права «Удалять»
    deleter = make_user(owner, "deleter", ["money.create", "money.delete"])
    assert deleter.delete(f"/api/money/{rec['id']}").status_code == 404  # чужую не видит — не удалит
    own = add(deleter).json()
    assert own["can_delete"] is True
    assert deleter.delete(f"/api/money/{own['id']}").status_code == 204


def test_balances(owner):
    add(owner, type_="income", amount=100000, category="Выручка зала", method="cash")
    add(owner, amount=30000, method="cash")
    add(owner, type_="income", amount=5000, category="Выручка зала", method="alif")
    balances = {b["method"]: b["amount"] for b in owner.get("/api/money/balances").json()}
    assert balances == {"alif": 5000, "dc": 0, "km": 0}  # смена не открыта — кассу не показываем; «Другое» — только если есть
    owner.post("/api/shifts/open", json={"opening": 20000})
    add(owner, amount=1000, method="cash")
    balances = {b["method"]: b["amount"] for b in owner.get("/api/money/balances").json()}
    assert balances["cash"] == 19000  # в кассе: 200 утром − 10 за смену
    cashier = make_user(owner, "cashier", ["money.create"])
    assert cashier.get("/api/money/balances").status_code == 403


def test_money_section_needs_permission(owner):
    seller = make_user(owner, "seller", ["sales"])
    assert period(seller).status_code == 403
    assert seller.post("/api/money", json={"type": "expense", "amount": 1, "category_id": 1, "method": "cash"}).status_code == 403
