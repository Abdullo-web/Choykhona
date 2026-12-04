"""Столы: открыть стол, добавлять блюда весь вечер, заказ гостя по QR (ждёт официанта), закрыть счёт = продажа
(склад, деньги, карта гостя), отменить счёт, права."""
from conftest import new_client
from test_sales import make_user, money_today, remaining, setup_menu


def setup_tables(owner):
    r = owner.post("/api/tables/quick-setup", json={"tables": 3, "topchans": 1})
    assert r.status_code == 201, r.text
    return r.json()


def test_quick_setup_and_rights(owner):
    m = setup_menu(owner)
    tables = setup_tables(owner)
    assert [t["name"] for t in tables] == ["Стол 1", "Стол 2", "Стол 3", "Топчан 1"] and tables[3]["kind"] == "topchan"
    waiter = make_user(owner, "waiter", ["sales"])
    seen = waiter.get("/api/tables").json()
    assert len(seen) == 4 and seen[0]["qr_token"] is None  # QR столов — только тому, кто настраивает
    assert waiter.post("/api/tables", json={"name": "Стол 9"}).status_code == 403
    assert make_user(owner, "cook", ["stock.move"]).get("/api/tables").status_code == 403
    assert m


def test_order_flow_and_close(owner):
    m = setup_menu(owner)
    table = setup_tables(owner)[0]
    waiter = make_user(owner, "waiter", ["sales"])
    order = waiter.post(f"/api/tables/{table['id']}/open", json={"guests_count": 4}).json()
    assert order["status"] == "open" and order["table_name"] == "Стол 1"
    # второй раз «открыть» — тот же счёт
    assert waiter.post(f"/api/tables/{table['id']}/open", json={}).json()["id"] == order["id"]
    waiter.post(f"/api/orders/{order['id']}/items", json={"lines": [{"dish_id": m["plov"], "qty": 2}]})
    order = waiter.post(f"/api/orders/{order['id']}/items", json={"lines": [{"dish_id": m["plov"], "qty": 1},
                                                                          {"dish_id": m["tea"], "qty": 2}]}).json()
    plov = next(i for i in order["items"] if i["dish_id"] == m["plov"])
    assert plov["qty"] == 3 and order["total"] == 3 * 3000 + 2 * 600
    order = waiter.patch(f"/api/orders/{order['id']}/items/{plov['id']}", json={"qty": 2}).json()
    assert order["total"] == 2 * 3000 + 2 * 600
    rice = remaining(owner, m["rice"])
    assert waiter.get("/api/tables").json()[0]["order"]["total"] == 7200  # стол занят, видна сумма

    # закрыть без способа оплаты нельзя; с ним — обычная продажа
    assert waiter.post(f"/api/orders/{order['id']}/close", json={"kind": "paid"}).json()["code"] == "method_required"
    r = waiter.post(f"/api/orders/{order['id']}/close", json={"kind": "paid", "method": "cash", "comment": "у окна"})
    assert r.status_code == 200, r.text
    sale = r.json()["sale"]
    assert sale["total"] == 7200 and sale["comment"] == "Стол 1 · у окна" and sale["guests_count"] == 4
    assert round(rice - remaining(owner, m["rice"]), 3) == 0.36  # склад списан при закрытии
    assert money_today(owner)["totals"]["income"] == 7200
    assert waiter.get("/api/tables").json()[0]["order"] is None  # стол свободен
    assert waiter.post(f"/api/orders/{order['id']}/items", json={"lines": [{"dish_id": m["tea"], "qty": 1}]}).json()["code"] == "order_closed"


def test_guest_qr_order(owner):
    m = setup_menu(owner)
    table = setup_tables(owner)[1]
    guest = new_client()  # без входа
    menu = guest.get(f"/api/public/tables/{table['qr_token']}").json()
    assert menu["table_name"] == "Стол 2" and {d["name_ru"] for d in menu["menu"]} >= {"Оши палов", "Чай"}
    assert next(d for d in menu["menu"] if d["section"] == "combo")["half_price"] is None
    r = guest.post(f"/api/public/tables/{table['qr_token']}/order",
                   json={"lines": [{"dish_id": m["plov"], "qty": 1}, {"dish_id": m["plov"], "half": True, "qty": 1}],
                         "note": "без лука"})
    assert r.status_code == 201, r.text
    assert [i["status"] for i in r.json()["items"]] == ["pending", "pending"] and r.json()["total"] == 0
    assert guest.get("/api/public/tables/nope").status_code == 404

    seen = owner.get("/api/tables").json()[1]["order"]
    assert seen["pending"] == 2 and seen["opened_by_name"] is None  # официант видит «новый заказ»
    order = owner.post(f"/api/orders/{seen['id']}/accept", json={}).json()
    assert order["pending"] == 0 and order["total"] == 3000 + 1800
    assert guest.get(f"/api/public/tables/{table['qr_token']}").json()["total"] == 4800

    # гость дозаказал, но официант не подтвердил — в продажу не попадёт
    guest.post(f"/api/public/tables/{table['qr_token']}/order", json={"lines": [{"dish_id": m["tea"], "qty": 3}]})
    sale = owner.post(f"/api/orders/{seen['id']}/close", json={"kind": "paid", "method": "alif"}).json()["sale"]
    assert sale["total"] == 4800 and all(l["dish_id"] != m["tea"] for l in sale["lines"])


def test_cancel(owner):
    m = setup_menu(owner)
    table = setup_tables(owner)[2]
    waiter = make_user(owner, "waiter", ["sales"])
    empty = waiter.post(f"/api/tables/{table['id']}/open", json={}).json()
    assert waiter.post(f"/api/orders/{empty['id']}/cancel", json={}).status_code == 204  # пустой — можно
    order = waiter.post(f"/api/tables/{table['id']}/open", json={}).json()
    waiter.post(f"/api/orders/{order['id']}/items", json={"lines": [{"dish_id": m["tea"], "qty": 1}]})
    assert waiter.post(f"/api/orders/{order['id']}/cancel", json={}).status_code == 403  # с блюдами — только с правом удалять
    assert owner.post(f"/api/orders/{order['id']}/close", json={"kind": "paid", "method": "cash"}).status_code == 200
    empty2 = owner.post(f"/api/tables/{table['id']}/open", json={}).json()
    assert owner.post(f"/api/orders/{empty2['id']}/close", json={"kind": "paid", "method": "cash"}).json()["code"] == "order_empty"


def test_delete_table(owner):
    setup_menu(owner)
    tables = setup_tables(owner)
    busy, free = tables[0], tables[1]
    waiter = make_user(owner, "waiter", ["sales"])
    assert waiter.delete(f"/api/tables/{free['id']}").status_code == 403  # удаляет только тот, кто настраивает столы
    waiter.post(f"/api/tables/{busy['id']}/open", json={})
    r = owner.delete(f"/api/tables/{busy['id']}")
    assert r.status_code == 422 and r.json()["code"] == "table_busy"  # за столом сидят — сначала закрыть счёт

    assert owner.delete(f"/api/tables/{free['id']}").status_code == 204
    names = [t["name"] for t in owner.get("/api/tables?include_hidden=true").json()]
    assert free["name"] not in names and len(names) == 3  # нет даже среди скрытых
    assert new_client().get(f"/api/public/tables/{free['qr_token']}").status_code == 404  # QR больше не работает
    assert owner.delete(f"/api/tables/{free['id']}").status_code == 404
