"""Проверки этапа 7: блюда, рецепт «на порцию» и «на казан», половинки, комбо, себестоимость, права."""
from conftest import new_client

# Плов из контекста: на порцию (сомони за кг/л)
PLOV = [("Рис девзира", "0.18", 28), ("Говядина", "0.13", 105), ("Морковь", "0.15", 7), ("Лук", "0.036", 5),
        ("Масло хлопковое", "0.036", 20), ("Нут", "0.018", 15), ("Чеснок", "0.009", 15), ("Зира", "0.001", 120),
        ("Соль", "0.003", 2)]


def make_user(owner, login, permissions):
    r = owner.post("/api/users", json={"name": login.title(), "login": login, "password": "pass123",
                                       "role": "user", "permissions": permissions})
    assert r.status_code == 201, r.text
    client = new_client()
    client.post("/api/auth/login", json={"login": login, "password": "pass123"})
    return client


def product(client, name, price_som=None, unit="kg"):
    pid = client.post("/api/stock/products", json={"name_ru": name, "name_tj": name, "unit": unit}).json()["id"]
    if price_som is not None:
        client.post("/api/stock/moves", json={"type": "in", "product_id": pid, "qty": "1", "unit_price": price_som * 100})
    return pid


def dish(client, **body):
    base = {"name_ru": "Блюдо", "name_tj": "Блюдо", "section": "hot", "price": 1000}
    r = client.post("/api/menu/dishes", json={**base, **body})
    assert r.status_code == 201, r.text
    return r.json()


def plov(owner, mode="portion"):
    recipe = []
    for name, qty, price in PLOV:
        pid = product(owner, name, price)
        # «на казан» вводим сколько всего положили в казан на 55 порций
        total = str(round(float(qty) * 55, 3)) if mode == "kazan" else qty
        recipe.append({"product_id": pid, "qty": total})
    return dish(owner, name_ru="Оши палов", name_tj="Оши палав", section="plov", price=3000, half_price=1800,
                recipe_mode=mode, kazan_portions=55 if mode == "kazan" else None, recipe=recipe)


def test_plov_cost_per_portion(owner):
    d = plov(owner)
    assert d["cost"] == 2117 and d["profit"] == 883 and d["profit_pct"] == 29.4
    assert d["half_price"] == 1800 and d["has_recipe"] and not d["missing_price"]


def test_kazan_divides_by_portions(owner):
    d = plov(owner, "kazan")
    rice = next(r for r in d["recipe"] if r["name_ru"] == "Рис девзира")
    assert rice["qty"] == 9.9 and rice["per_portion"] == 0.18
    assert d["cost"] == 2117  # то же, что «на порцию»


def test_marks_no_recipe_no_price_loss(owner):
    lagman = dish(owner, name_ru="Лагман", section="soups")
    assert lagman["has_recipe"] is False and lagman["cost"] is None
    katyk = product(owner, "Катык")  # не покупали — нет цены закупки
    d = dish(owner, recipe=[{"product_id": katyk, "qty": "0.2"}])
    assert d["missing_price"] is True
    beef = product(owner, "Говядина", 105)
    kavurdok = dish(owner, name_ru="Кавурдок", price=2400, recipe=[{"product_id": beef, "qty": "0.25"}])
    assert kavurdok["profit"] == -225 and kavurdok["profit_pct"] < 0  # в убытке


def test_combo(owner):
    p = plov(owner)
    tea = dish(owner, name_ru="Чай зелёный", section="tea", price=600)
    lunch = dish(owner, name_ru="Бизнес-ланч", section="combo", price=4000,
                 combo=[{"dish_id": p["id"], "qty": 1}, {"dish_id": tea["id"], "qty": 1}])
    assert lunch["is_combo"] and lunch["separate_price"] == 3600 and lunch["cost"] == 2117
    assert [c["name_ru"] for c in lunch["combo"]] == ["Оши палов", "Чай зелёный"]
    # комбо в комбо нельзя
    r = owner.post("/api/menu/dishes", json={"name_ru": "X", "name_tj": "X", "section": "combo", "price": 1,
                                             "combo": [{"dish_id": lunch["id"], "qty": 1}]})
    assert r.status_code == 422 and r.json()["code"] == "combo_dish_invalid"
    # блюдо из комбо при удалении скрывается
    assert owner.delete(f"/api/menu/dishes/{tea['id']}").json() == {"result": "hidden"}
    assert "Чай зелёный" not in [d["name_ru"] for d in owner.get("/api/menu/dishes").json()]
    # комбо со скрытым блюдом можно пересохранить (например, поменять цену)
    body = {"name_ru": "Бизнес-ланч", "name_tj": "Бизнес-ланч", "section": "combo", "price": 4200,
            "combo": [{"dish_id": p["id"], "qty": 1}, {"dish_id": tea["id"], "qty": 1}]}
    assert owner.put(f"/api/menu/dishes/{lunch['id']}", json=body).status_code == 200


def test_update_replaces_recipe_and_cost_follows_price(owner):
    beef = product(owner, "Говядина", 100)
    d = dish(owner, recipe=[{"product_id": beef, "qty": "0.2"}])
    assert d["cost"] == 2000
    owner.post("/api/stock/moves", json={"type": "in", "product_id": beef, "qty": "1", "unit_price": 12000})
    assert owner.get(f"/api/menu/dishes/{d['id']}").json()["cost"] == 2400  # по последней цене
    onion = product(owner, "Лук", 5)
    body = {"name_ru": "Блюдо", "name_tj": "Блюдо", "section": "hot", "price": 1000,
            "recipe": [{"product_id": onion, "qty": "0.1"}]}
    updated = owner.put(f"/api/menu/dishes/{d['id']}", json=body).json()
    assert [r["name_ru"] for r in updated["recipe"]] == ["Лук"] and updated["cost"] == 50


def test_product_in_recipe_is_hidden_not_deleted(owner):
    salt = product(owner, "Соль")
    dish(owner, recipe=[{"product_id": salt, "qty": "0.003"}])
    assert owner.delete(f"/api/stock/products/{salt}").json() == {"result": "hidden"}


def test_validation(owner):
    beef = product(owner, "Говядина", 100)
    r = owner.post("/api/menu/dishes", json={"name_ru": "X", "name_tj": "X", "section": "hot", "price": 1,
                                             "recipe_mode": "kazan", "recipe": [{"product_id": beef, "qty": "5"}]})
    assert r.status_code == 422  # «на казан» без числа порций
    r = owner.post("/api/menu/dishes", json={"name_ru": "X", "name_tj": "X", "section": "hot", "price": 1,
                                             "recipe": [{"product_id": 99999, "qty": "1"}]})
    assert r.status_code == 422 and r.json()["code"] == "product_invalid"


def test_permissions(owner):
    beef = product(owner, "Говядина", 100)
    dish(owner, recipe=[{"product_id": beef, "qty": "0.2"}])
    seller = make_user(owner, "seller", ["sales"])
    dishes = seller.get("/api/menu/dishes").json()
    assert dishes[0]["cost"] is None and dishes[0]["profit"] is None  # без права «цены»
    assert seller.post("/api/menu/dishes", json={"name_ru": "X", "name_tj": "X", "section": "hot", "price": 1}).status_code == 403
    assert seller.get("/api/menu/products").status_code == 403
    cook = make_user(owner, "cook", ["menu"])
    assert cook.get("/api/menu/products").json()[0]["last_price"] is None
    stranger = make_user(owner, "stranger", ["money.create"])
    assert stranger.get("/api/menu/dishes").status_code == 403
