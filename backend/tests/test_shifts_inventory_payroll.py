"""Закрытие смены (сверка кассы), инвентаризация (пересчёт склада), зарплата и авансы."""
from conftest import new_client
from test_sales import make_user, money_today, remaining, sell, setup_menu


def cat_id(client, name):
    return next(c["id"] for c in client.get("/api/categories").json() if c["name_ru"] == name)


def test_shift_close(owner):
    m = setup_menu(owner)
    owner.post("/api/money", json={"type": "income", "amount": 50000, "category_id": cat_id(owner, "Прочий доход"),
                                   "method": "cash", "comment": "начальная касса"})
    sell(owner, [{"dish_id": m["plov"], "qty": 2}])  # +60,00 наличными
    sell(owner, [{"dish_id": m["tea"], "qty": 1}], method="alif")
    p = owner.get("/api/shifts/preview").json()
    # приход товара в setup_menu был без «оплачено из кассы», поэтому наличных: 500 + 60
    assert p["expected_cash"] == 56000 and p["sales_count"] == 2 and p["revenue"] == 6600
    assert {b["method"]: b["amount"] for b in p["by_method"]} == {"cash": 6000, "alif": 600}

    s = owner.post("/api/shifts", json={"counted": 55500, "comment": "не хватает", "write_difference": True}).json()
    assert s["difference"] == -500 and s["written"]
    assert owner.get("/api/shifts/preview").json()["expected_cash"] == 55500  # теперь касса сходится
    rec = next(r for r in money_today(owner)["items"] if r["comment"] == "Закрытие смены: недостача кассы")
    assert rec["type"] == "expense" and rec["source"] == "shift" and not rec["can_delete"]
    same = owner.post("/api/shifts", json={"counted": 55500}).json()
    assert same["difference"] == 0 and not same["written"]
    cashier = make_user(owner, "kassa", ["money.create"])
    assert cashier.get("/api/shifts").json() == []  # чужие закрытия не видит
    assert len(owner.get("/api/shifts").json()) == 2


def test_inventory(owner):
    m = setup_menu(owner)  # рис 10 кг, говядина 10 кг, чай 5 кг
    r = owner.post("/api/stock/inventories", json={"comment": "конец месяца", "lines": [
        {"product_id": m["rice"], "counted": "8.5"}, {"product_id": m["tea_leaf"], "counted": "5.2"},
        {"product_id": m["beef"], "counted": "10"}]})
    assert r.status_code == 201, r.text
    inv = r.json()
    by = {l["product_id"]: l for l in inv["lines"]}
    assert by[m["rice"]]["difference"] == -1.5 and by[m["tea_leaf"]]["difference"] == 0.2 and by[m["beef"]]["difference"] == 0
    assert inv["changed"] == 2 and inv["loss_value"] == 4200  # 1,5 кг × 28 сом.
    assert remaining(owner, m["rice"]) == 8.5 and remaining(owner, m["tea_leaf"]) == 5.2
    assert owner.get("/api/stock/inventories").json()[0]["id"] == inv["id"]
    # излишек — приход без цены: в закупки и деньги не попадает
    assert money_today(owner)["totals"]["expense"] == 0
    assert make_user(owner, "seller", ["sales"]).post("/api/stock/inventories", json={"lines": [
        {"product_id": m["rice"], "counted": "1"}]}).status_code == 403


def test_payroll(owner):
    waiter = owner.post("/api/users", json={"name": "Фаррух", "login": "farrukh", "password": "pass123", "role": "user",
                                            "permissions": ["sales"]}).json()
    rows = owner.get("/api/payroll").json()
    assert [r["name"] for r in rows] == ["Фаррух"]  # владельца в списке нет
    owner.put(f"/api/payroll/{waiter['id']}/salary", json={"salary_month": 300000})
    owner.post(f"/api/payroll/{waiter['id']}/entries", json={"kind": "accrual", "amount": 300000, "comment": "ноябрь"})
    d = owner.post(f"/api/payroll/{waiter['id']}/entries", json={"kind": "advance", "amount": 100000, "method": "alif"}).json()
    assert d["salary_month"] == 300000 and d["balance"] == 200000 and d["advances_this_month"] == 100000
    owner.post(f"/api/payroll/{waiter['id']}/entries", json={"kind": "penalty", "amount": 5000, "comment": "разбил пиалу"})
    d = owner.post(f"/api/payroll/{waiter['id']}/entries", json={"kind": "payment", "amount": 195000}).json()
    assert d["balance"] == 0 and d["paid"] == 295000
    money = money_today(owner)
    salary = [r for r in money["items"] if r["category_ru"] == "Зарплата"]
    assert sorted(r["amount"] for r in salary) == [100000, 195000] and all(r["source"] == "payroll" for r in salary)
    assert owner.delete(f"/api/money/{salary[0]['id']}").json()["code"] == "linked_to_payroll"
    # удалили выдачу — удалился и расход
    payment = next(e for e in d["entries"] if e["kind"] == "payment")
    d = owner.delete(f"/api/payroll/entries/{payment['id']}").json()
    assert d["balance"] == 195000 and len([r for r in money_today(owner)["items"] if r["category_ru"] == "Зарплата"]) == 1
    assert make_user(owner, "manager2", ["money.create"]).get("/api/payroll").status_code == 403
    assert new_client().get("/api/payroll").status_code == 401
