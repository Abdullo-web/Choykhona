"""Экран кухни: тикеты из кассы, со стола и по QR; чай не идёт на кухню; комбо раскрывается;
повар меняет статус; удалённая продажа и отменённый счёт пропадают с экрана; права."""
from conftest import new_client
from test_sales import make_user, sell, setup_menu
from test_tables import setup_tables


def board(client):
    r = client.get("/api/kitchen")
    assert r.status_code == 200, r.text
    return r.json()


def test_cashier_sale_goes_to_kitchen(owner):
    m = setup_menu(owner)
    cook = make_user(owner, "cook", ["kitchen"])
    assert sell(owner, [{"dish_id": m["plov"], "qty": 2}, {"dish_id": m["tea"], "qty": 3}], comment="с собой").status_code == 201
    sell(owner, [{"dish_id": m["tea"], "qty": 1}])  # только чай — кухне нечего готовить
    sell(owner, [{"dish_id": m["lunch"], "qty": 2}])  # бизнес-ланч = плов + чай
    b = board(cook)
    assert [t["number"] for t in b["tickets"]] == [1, 2]
    first, lunch = b["tickets"]
    assert first["source"] == "cashier" and first["note"] == "с собой" and first["status"] == "new"
    assert [(i["name_ru"], i["qty"]) for i in first["items"]] == [("Оши палов", 2)]
    assert [(i["name_ru"], i["qty"]) for i in lunch["items"]] == [("Оши палов", 2)]

    # новый → готовится → готово → (ошибка) обратно
    tid = first["id"]
    assert cook.post(f"/api/kitchen/{tid}/status", json={"status": "cooking"}).json()["started_at"]
    assert cook.post(f"/api/kitchen/{tid}/status", json={"status": "ready"}).json()["ready_at"]
    b = board(cook)
    assert [t["id"] for t in b["tickets"]] == [lunch["id"]] and [t["id"] for t in b["ready"]] == [tid]
    cook.post(f"/api/kitchen/{tid}/status", json={"status": "cooking"})
    assert len(board(cook)["tickets"]) == 2 and board(cook)["ready"] == []


def test_deleted_sale_disappears(owner):
    m = setup_menu(owner)
    sale = sell(owner, [{"dish_id": m["plov"], "qty": 1}]).json()["sale"]
    assert len(board(owner)["tickets"]) == 1
    assert owner.delete(f"/api/sales/{sale['id']}").status_code == 204
    assert board(owner)["tickets"] == []


def test_tables_and_qr(owner):
    m = setup_menu(owner)
    table = setup_tables(owner)[0]
    waiter = make_user(owner, "waiter", ["sales"])
    order = waiter.post(f"/api/tables/{table['id']}/open", json={}).json()
    waiter.post(f"/api/orders/{order['id']}/items", json={"lines": [{"dish_id": m["plov"], "qty": 2}]})
    waiter.post(f"/api/orders/{order['id']}/items", json={"lines": [{"dish_id": m["plov"], "qty": 1}]})
    b = board(owner)
    assert [(t["label"], t["source"], t["items"][0]["qty"]) for t in b["tickets"]] == [
        ("Стол 1", "waiter", 2), ("Стол 1", "waiter", 1)]  # каждое добавление — отдельный тикет

    # закрытие счёта не создаёт новый тикет
    waiter.post(f"/api/orders/{order['id']}/close", json={"kind": "paid", "method": "cash"})
    assert len(board(owner)["tickets"]) == 2

    # гость по QR: на кухню только после подтверждения официанта
    t2 = owner.get("/api/tables").json()[1]
    guest = new_client()
    guest.post(f"/api/public/tables/{t2['qr_token']}/order",
               json={"lines": [{"dish_id": m["plov"], "qty": 1}], "note": "без лука"})
    assert len(board(owner)["tickets"]) == 2
    qr_order = waiter.get("/api/tables").json()[1]["order"]
    assert waiter.post(f"/api/orders/{qr_order['id']}/accept", json={}).status_code == 200
    qr = board(owner)["tickets"][-1]
    assert qr["label"] == t2["name"] and qr["source"] == "qr" and qr["items"][0]["note"] == "без лука"

    # отменили счёт — его тикеты убираются
    assert owner.post(f"/api/orders/{qr_order['id']}/cancel", json={}).status_code == 204
    assert len(board(owner)["tickets"]) == 2


def test_dish_flag_and_rights(owner):
    m = setup_menu(owner)
    dishes = {d["id"]: d for d in owner.get("/api/menu/dishes").json()}
    assert dishes[m["plov"]]["to_kitchen"] is True and dishes[m["tea"]]["to_kitchen"] is False
    waiter = make_user(owner, "waiter", ["sales"])
    assert waiter.get("/api/kitchen").status_code == 403
    cook = make_user(owner, "cook", ["kitchen"])
    assert cook.post("/api/sales", json={"lines": [{"dish_id": m["plov"], "qty": 1}], "kind": "paid",
                                         "method": "cash"}).status_code == 403
    other = new_client()
    assert other.get("/api/kitchen").status_code == 401
