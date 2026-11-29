"""Карты гостей: вид карты и её блюда, штампы при продаже (½ = ½ штампа), подарок со списанием со склада,
удаление продажи снимает штампы, права кассира, страница гостя без входа и «взять карту» по QR."""
from conftest import new_client
from test_sales import make_user, remaining, sell, setup_menu


def make_program(owner, m, **extra):
    body = {"name_ru": "Карта плова", "stamps_needed": 3, "reward_ru": "Плов в подарок",
            "reward_dish_id": m["plov"], "theme": "saffron", "dish_ids": [m["plov"]], **extra}
    r = owner.post("/api/loyalty/programs", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def make_card(client, program_id, name="Фарход"):
    r = client.post("/api/loyalty/cards", json={"program_id": program_id, "name": name, "phone": "+992 90 000"})
    assert r.status_code == 201, r.text
    return r.json()


def test_program_dishes_add_and_remove(owner):
    m = setup_menu(owner)
    program = make_program(owner, m)
    assert program["name_tj"] == "Карта плова" and [d["id"] for d in program["dishes"]] == [m["plov"]]
    body = {"name_ru": "Карта плова", "stamps_needed": 3, "reward_ru": "Плов", "theme": "saffron",
            "dish_ids": [m["plov"], m["lunch"], m["tea"]]}
    updated = owner.put(f"/api/loyalty/programs/{program['id']}", json=body).json()
    assert {d["id"] for d in updated["dishes"]} == {m["plov"], m["lunch"], m["tea"]}  # добавили два блюда
    body["dish_ids"] = [m["lunch"]]
    updated = owner.put(f"/api/loyalty/programs/{program['id']}", json=body).json()
    assert [d["id"] for d in updated["dishes"]] == [m["lunch"]]  # убрали
    assert owner.post("/api/loyalty/programs", json={**body, "dish_ids": [99999]}).json()["code"] == "dish_invalid"


def test_sale_stamps_half_and_reward(owner):
    m = setup_menu(owner)
    program = make_program(owner, m)
    card = make_card(owner, program["id"])
    assert len(card["code"]) == 6 and card["stamps"] == 0
    r = sell(owner, [{"dish_id": m["plov"], "qty": 2}, {"dish_id": m["plov"], "half": True, "qty": 1},
                     {"dish_id": m["tea"], "qty": 3}], card_id=card["id"])
    assert r.status_code == 201, r.text
    assert r.json()["loyalty"] == {"card_id": card["id"], "name": "Фарход", "added": 2.5, "stamps": 2.5,
                                   "stamps_needed": 3, "rewards_ready": 0}  # чай не в списке карты
    sell(owner, [{"dish_id": m["plov"], "qty": 1}], card_id=card["id"])
    detail = owner.get(f"/api/loyalty/cards/{card['id']}").json()
    assert detail["stamps"] == 3.5 and detail["rewards_ready"] == 1

    rice_before = remaining(owner, m["rice"])
    redeemed = owner.post(f"/api/loyalty/cards/{card['id']}/redeem", json={}).json()
    assert redeemed["stamps"] == 0.5 and redeemed["rewards"] == 1  # остаток переходит дальше
    assert round(rice_before - remaining(owner, m["rice"]), 3) == 0.18  # подарочный плов списан со склада
    assert owner.post(f"/api/loyalty/cards/{card['id']}/redeem", json={}).json()["code"] == "not_enough_stamps"

    # обед персонала штампов не даёт
    r = owner.post("/api/sales", json={"lines": [{"dish_id": m["plov"], "qty": 1}], "kind": "staff",
                                       "card_id": card["id"]})
    assert r.status_code == 201 and r.json()["loyalty"] is None


def test_delete_sale_removes_stamps(owner):
    m = setup_menu(owner)
    card = make_card(owner, make_program(owner, m)["id"])
    sale = sell(owner, [{"dish_id": m["plov"], "qty": 2}], card_id=card["id"]).json()["sale"]
    assert owner.get(f"/api/loyalty/cards/{card['id']}").json()["stamps"] == 2
    assert owner.delete(f"/api/sales/{sale['id']}").status_code == 204
    detail = owner.get(f"/api/loyalty/cards/{card['id']}").json()
    assert detail["stamps"] == 0 and detail["total_stamps"] == 0
    assert [e["kind"] for e in detail["events"]][:2] == ["unstamp", "stamp"]


def test_cashier_rights(owner):
    m = setup_menu(owner)
    program = make_program(owner, m)
    cashier = make_user(owner, "kassir", ["sales"])
    other = make_user(owner, "money", ["money.create"])
    assert other.get("/api/loyalty/programs").status_code == 403
    progs = cashier.get("/api/loyalty/programs").json()
    assert progs[0]["join_token"] is None  # QR для стойки — только управляющему
    card = make_card(cashier, program["id"], "Мадина")  # кассир может выдать карту
    assert cashier.get("/api/loyalty/cards").json() == []  # весь список — нет, только поиск
    assert [c["id"] for c in cashier.get("/api/loyalty/cards?q=" + card["code"]).json()] == [card["id"]]
    assert [c["id"] for c in cashier.get("/api/loyalty/cards?q=мад").json()] == [card["id"]]
    assert cashier.get(f"/api/loyalty/cards/by-token/{card["token"]}").json()["id"] == card["id"]
    # штампы вручную — нельзя (только через продажу)
    assert cashier.post(f"/api/loyalty/cards/{card['id']}/stamps", json={"count": 5}).status_code == 403
    assert owner.post(f"/api/loyalty/cards/{card['id']}/stamps", json={"count": 3}).json()["rewards_ready"] == 1
    assert owner.post(f"/api/loyalty/cards/{card['id']}/stamps", json={"count": -10}).json()["stamps"] == 0
    day = __import__("test_sales").today()
    kinds = [a["kind"] for a in owner.get(f"/api/journal/actions?date_from={day}&date_to={day}").json()]
    assert {"loyalty_program_create", "loyalty_card_create", "loyalty_stamp"} <= set(kinds)


def test_public_card_and_join(owner):
    m = setup_menu(owner)
    program = make_program(owner, m)
    guest = new_client()  # без входа
    info = guest.get(f"/api/public/join/{program['join_token']}").json()
    assert info["program"]["name_ru"] == "Карта плова" and info["program"]["dishes"][0]["name_ru"] == "Оши палов"
    token = guest.post(f"/api/public/join/{program['join_token']}", json={"name": "  Шахло ", "phone": ""}).json()["token"]
    card = guest.get(f"/api/public/cards/{token}").json()
    assert card["name"] == "Шахло" and card["stamps"] == 0 and card["tenant_name"]
    assert "id" not in card and "phone" not in card
    manifest = guest.get(f"/api/public/cards/{token}/manifest.webmanifest")
    assert manifest.json()["start_url"] == f"/c/{token}"
    assert guest.get("/api/public/cards/nope").status_code == 404
    # карта появилась у чайханы, штамп за продажу виден гостю
    found = owner.get("/api/loyalty/cards?q=Шахло").json()[0]
    sell(owner, [{"dish_id": m["plov"], "qty": 1}], card_id=found["id"])
    assert guest.get(f"/api/public/cards/{token}").json()["stamps"] == 1
    # скрытая карта больше не открывается
    owner.patch(f"/api/loyalty/cards/{found['id']}", json={"is_active": False})
    assert guest.get(f"/api/public/cards/{token}").status_code == 404
    # защита от мусора: не больше 10 новых карт в час с одного адреса
    codes = [guest.post(f"/api/public/join/{program['join_token']}", json={"name": f"Г{i}"}).status_code
             for i in range(12)]
    assert codes.count(201) == 9 and codes[-1] == 429
