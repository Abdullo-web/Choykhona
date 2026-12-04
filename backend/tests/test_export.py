"""Выгрузка в Excel: книга открывается, листы по правам, суммы в сомони."""
from datetime import timedelta
from io import BytesIO

from conftest import new_client
from openpyxl import load_workbook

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


def excel(client, d1, d2, lang="ru"):
    return client.get(f"/api/export/excel?date_from={d1.isoformat()}&date_to={d2.isoformat()}&lang={lang}")


def test_excel_full(owner):
    rice = owner.post("/api/stock/products", json={"name_ru": "Рис", "name_tj": "Биринҷ", "unit": "kg"}).json()["id"]
    owner.post("/api/stock/moves", json={"type": "in", "product_id": rice, "qty": "10", "unit_price": 2800})
    plov = owner.post("/api/menu/dishes", json={"name_ru": "Оши палов", "name_tj": "Оши палав", "section": "plov",
                                                "price": 3000, "recipe": [{"product_id": rice, "qty": "0.2"}]}).json()["id"]
    gid = owner.post("/api/guests", json={"name": "Рустам"}).json()["id"]
    owner.post("/api/sales", json={"lines": [{"dish_id": plov, "qty": 2}], "kind": "paid", "method": "cash"})
    owner.post("/api/sales", json={"lines": [{"dish_id": plov, "qty": 1}], "kind": "credit", "guest_id": gid})

    r = excel(owner, today() - timedelta(days=6), today())
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert "attachment" in r.headers["content-disposition"]
    wb = load_workbook(BytesIO(r.content))
    for name in ("Сводка", "По дням", "Чеки", "Блюда", "Деньги", "Склад", "Поставщики", "Долги гостей"):
        assert name in wb.sheetnames, name
    checks = list(wb["Чеки"].iter_rows(values_only=True))
    assert checks[0][0] == "№" and len(checks) == 3
    assert checks[1][5] == 60.0 and checks[1][9] == "Оши палов ×2"  # сумма в сомони, состав чека
    assert checks[2][3] == "В долг" and checks[2][7] == "Рустам"
    dishes = list(wb["Блюда"].iter_rows(values_only=True))
    assert dishes[1][0] == "Оши палов" and dishes[1][1] == 3
    guests = list(wb["Долги гостей"].iter_rows(values_only=True))
    assert guests[1][0] == "Рустам" and guests[1][2] == 30.0

    tj = load_workbook(BytesIO(excel(owner, today(), today(), "tj").content))
    assert "Хулоса" in tj.sheetnames and list(tj["Хӯрокҳо"].iter_rows(values_only=True))[1][0] == "Оши палав"


def test_excel_rights(owner):
    cashier = make_user(owner, "kassir", ["sales"])
    assert excel(cashier, today(), today()).status_code == 403
    manager = make_user(owner, "manager", ["reports"])
    wb = load_workbook(BytesIO(excel(manager, today(), today()).content))
    assert "Чеки" in wb.sheetnames
    assert "Деньги" not in wb.sheetnames and "Поставщики" not in wb.sheetnames and "Долги гостей" not in wb.sheetnames
    assert excel(owner, today(), today() - timedelta(days=1)).status_code == 422  # период наоборот
