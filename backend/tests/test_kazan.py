"""Казан: повар записал, что взял (10 кг мяса, 2 кг риса…) и сколько порций выйдет.
Продукты списываются сразу, продажи плова их больше не списывают (без двойного списания), себестоимость — из казана."""
from test_sales import make_user, remaining, sell, setup_menu


def kazan(client, dish, items, portions=10):
    return client.post("/api/kazan", json={"dish_id": dish, "portions": portions,
                                           "items": [{"product_id": p, "qty": q} for p, q in items]})


def test_kazan_writes_off_once(owner):
    m = setup_menu(owner)  # рис 10 кг по 28, говядина 10 кг по 105
    cook = make_user(owner, "cook", ["stock.move"])
    prefill = {d["name_ru"]: d for d in cook.get("/api/kazan/dishes").json()}
    assert "Бизнес-ланч" not in prefill  # комбо в казан не закладывают
    assert prefill["Оши палов"]["portions"] == 10 and prefill["Оши палов"]["items"][0]["qty"] == 1.8  # 0,18 × 10

    r = kazan(cook, m["plov"], [(m["beef"], "4"), (m["rice"], "2")], portions=20)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["switched"] is True and body["shortage"] == []
    k = body["kazan"]
    assert k["portions"] == 20 and k["cost"] is None  # повар без права «цены» сумм не видит
    per = {i["name_ru"]: i["per_portion"] for i in k["items"]}
    assert per == {"Говядина": 0.2, "Рис": 0.1}  # калькулятор: на 1 порцию
    assert remaining(owner, m["beef"]) == 6 and remaining(owner, m["rice"]) == 8

    sell(owner, [{"dish_id": m["plov"], "qty": 3}, {"dish_id": m["plov"], "half": True, "qty": 1}])
    assert remaining(owner, m["beef"]) == 6 and remaining(owner, m["rice"]) == 8  # второй раз не списали
    mine = owner.get("/api/kazan").json()[0]
    assert mine["sold"] == 3.5 and mine["cost"] == 4 * 10500 + 2 * 2800  # владелец видит деньги
    assert mine["cost_per_portion"] == round((4 * 10500 + 2 * 2800) / 20)
    sale = owner.get("/api/sales").json()
    assert sale and "Оши палов" in str(sale)

    # Комбо с пловом: плов не списывается, чай — по рецепту
    tea_before = remaining(owner, m["tea_leaf"])
    sell(owner, [{"dish_id": m["lunch"], "qty": 1}])
    assert remaining(owner, m["beef"]) == 6 and round(tea_before - remaining(owner, m["tea_leaf"]), 3) == 0.05


def test_kazan_delete_and_mode(owner):
    m = setup_menu(owner)
    k = kazan(owner, m["plov"], [(m["beef"], "3")]).json()["kazan"]
    assert remaining(owner, m["beef"]) == 7
    listed = owner.get("/api/stock/moves?date_from=2000-01-01&date_to=2100-01-01").json()
    assert all(x["type"] != "cook" for x in listed["moves"])  # казан — одной строкой, не по продуктам
    assert listed["kazans"][0]["dish_ru"] == "Оши палов" and listed["kazans"][0]["items"][0]["qty"] == 3
    history = owner.get(f"/api/stock/products/{m['beef']}").json()["history"]
    cook_move = next(x for x in history if x["type"] == "cook")
    assert owner.delete(f"/api/stock/moves/{cook_move['id']}").status_code == 409  # только вместе с казаном
    cook = make_user(owner, "cook", ["stock.move"])
    assert cook.delete(f"/api/kazan/{k['id']}").status_code == 403
    assert owner.delete(f"/api/kazan/{k['id']}").status_code == 204
    assert remaining(owner, m["beef"]) == 10  # продукты вернулись

    # Вернуть «списывать при продаже»
    assert owner.put(f"/api/kazan/dishes/{m['plov']}/mode", json={"cook_writeoff": False}).status_code == 204
    sell(owner, [{"dish_id": m["plov"], "qty": 1}])
    assert remaining(owner, m["beef"]) == 9.87


def test_kazan_shortage_and_rights(owner):
    m = setup_menu(owner)
    r = kazan(owner, m["plov"], [(m["zira"], "0.05")])  # зиры почти нет
    sh = r.json()["shortage"]
    assert sh[0]["name_ru"] == "Зира" and sh[0]["written"] == 0.002
    assert r.json()["kazan"]["items"][0]["qty"] == 0.05  # в казан записано, сколько реально положил
    waiter = make_user(owner, "waiter", ["sales"])
    assert kazan(waiter, m["plov"], [(m["rice"], "1")]).status_code == 403
    assert kazan(owner, m["lunch"], [(m["rice"], "1")]).json()["code"] == "dish_invalid"


def test_sales_day_shows_dishes(owner):
    m = setup_menu(owner)
    sell(owner, [{"dish_id": m["plov"], "qty": 2}, {"dish_id": m["lunch"], "qty": 1}])
    day = owner.get("/api/stock/moves?date_from=2000-01-01&date_to=2100-01-01").json()["sales_days"][0]
    rice = next(p for p in day["products"] if p["name_ru"] == "Рис")
    assert rice["qty"] == 0.54  # 3 порции плова (2 + в ланче) × 0,18
    assert {d["name_ru"]: d["qty"] for d in rice["dishes"]} == {"Оши палов": 0.36, "Бизнес-ланч": 0.18}
