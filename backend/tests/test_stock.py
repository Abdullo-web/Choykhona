"""Проверки этапа 5: товары, приход / расход / списание, остатки, партии, фото чека, права, связь с деньгами."""
import base64
from datetime import timedelta

from conftest import new_client

from app.common.time import now_in

# Самая маленькая настоящая картинка PNG (1×1 пиксель)
PNG = base64.b64encode(bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
)).decode()


def today():
    return now_in("Asia/Dushanbe").date()


def make_user(owner, login, permissions):
    r = owner.post("/api/users", json={"name": login.title(), "login": login, "password": "pass123",
                                       "role": "user", "permissions": permissions})
    assert r.status_code == 201, r.text
    client = new_client()
    client.post("/api/auth/login", json={"login": login, "password": "pass123"})
    return client


def product(client, name="Баранина", unit="kg", **extra):
    r = client.post("/api/stock/products", json={"name_ru": name, "name_tj": name, "unit": unit, **extra})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def move(client, pid, type_="in", qty="10", **extra):
    return client.post("/api/stock/moves", json={"type": type_, "product_id": pid, "qty": qty, **extra})


def stock(client, pid):
    return next(p for p in client.get("/api/stock/products").json()["products"] if p["id"] == pid)


def test_in_out_writeoff_and_remaining(owner):
    pid = product(owner, min_qty="5")
    assert move(owner, pid, qty="10", unit_price=11000).status_code == 201
    assert move(owner, pid, "out", "2.5").status_code == 201
    assert move(owner, pid, "writeoff", "0.8", comment="испортилось").status_code == 201
    p = stock(owner, pid)
    assert p["remaining"] == 6.7 and p["low"] is False and p["last_price"] == 11000
    r = move(owner, pid, "out", "7")
    assert r.status_code == 409 and r.json()["code"] == "insufficient_stock" and r.json()["remaining"] == 6.7
    move(owner, pid, "out", "2")
    assert stock(owner, pid)["low"] is True  # 4,7 ≤ 5


def test_total_rounding_and_stock_value(owner):
    pid = product(owner)
    r = move(owner, pid, qty="0.333", unit_price=10050)  # 0,333 × 100,50 = 33,4665 → 33,47
    assert r.json()["total"] == 3347
    egg = product(owner, "Яйцо", "pcs")
    move(owner, egg, qty="30", unit_price=180)
    overview = owner.get("/api/stock/products").json()
    assert overview["stock_value"] == 3347 + 5400


def test_price_required_for_incoming(owner):
    pid = product(owner)
    r = move(owner, pid)
    assert r.status_code == 422 and r.json()["code"] == "price_required"


def test_paid_from_cash_creates_purchase_expense(owner):
    pid = product(owner)
    m = move(owner, pid, qty="10", unit_price=11000, paid_from_cash=True, method="alif", comment="для плова").json()
    assert m["paid"] is True
    d = today().isoformat()
    money = owner.get(f"/api/money?date_from={d}&date_to={d}").json()["items"]
    assert len(money) == 1
    rec = money[0]
    assert rec["amount"] == 110000 and rec["category_ru"] == "Закупка продуктов" and rec["method"] == "alif"
    assert rec["comment"] == "Баранина 10 кг · для плова" and rec["source"] == "stock" and not rec["can_delete"]
    r = owner.delete(f"/api/money/{rec['id']}")
    assert r.status_code == 409 and r.json()["code"] == "linked_to_stock"
    assert owner.delete(f"/api/stock/moves/{m['id']}").status_code == 204
    assert owner.get(f"/api/money?date_from={d}&date_to={d}").json()["items"] == []  # расход удалился вместе


def test_cannot_delete_incoming_already_used(owner):
    pid = product(owner)
    m = move(owner, pid, qty="10", unit_price=100).json()
    move(owner, pid, "out", "8")
    r = owner.delete(f"/api/stock/moves/{m['id']}")
    assert r.status_code == 409 and r.json()["code"] == "stock_would_be_negative"


def test_last_price_recomputed_after_delete(owner):
    pid = product(owner)
    move(owner, pid, qty="5", unit_price=10500)
    second = move(owner, pid, qty="5", unit_price=11200).json()
    assert stock(owner, pid)["last_price"] == 11200
    owner.delete(f"/api/stock/moves/{second['id']}")
    assert stock(owner, pid)["last_price"] == 10500


def test_batches_fifo_and_expiry(owner):
    pid = product(owner, "Говядина", shelf_days=3)
    move(owner, pid, qty="5", unit_price=10500, date=(today() - timedelta(days=2)).isoformat())
    move(owner, pid, qty="8", unit_price=10500)
    move(owner, pid, "out", "3")  # уходит из старой партии
    batches = owner.get(f"/api/stock/products/{pid}").json()["batches"]
    assert batches == [
        {"date": (today() - timedelta(days=2)).isoformat(), "qty_left": 2.0, "days_left": 1},
        {"date": today().isoformat(), "qty_left": 8.0, "days_left": 3},
    ]


def test_receipt_photo(owner):
    pid = product(owner)
    m = move(owner, pid, qty="1", unit_price=100, photo=f"data:image/png;base64,{PNG}").json()
    assert m["has_photo"]
    r = owner.get(f"/api/stock/moves/{m['id']}/photo")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    bad = move(owner, pid, qty="1", unit_price=100, photo=base64.b64encode(b"<script>").decode())
    assert bad.status_code == 422 and bad.json()["code"] == "photo_invalid"
    owner.delete(f"/api/stock/moves/{m['id']}")
    assert owner.get(f"/api/stock/moves/{m['id']}/photo").status_code == 404


def test_permissions(owner):
    pid = product(owner)
    move(owner, pid, qty="10", unit_price=11000)
    helper = make_user(owner, "helper", ["stock.move", "products.create"])
    p = stock(helper, pid)
    assert p["last_price"] is None and p["value"] is None  # без права «цены» цен не видно
    assert helper.get("/api/stock/products").json()["stock_value"] is None
    moves = helper.get(f"/api/stock/moves?date_from={today()}&date_to={today()}").json()["moves"]
    assert moves[0]["unit_price"] is None and moves[0]["can_delete"] is False
    assert helper.delete(f"/api/stock/moves/{moves[0]['id']}").status_code == 403
    assert helper.patch(f"/api/stock/products/{pid}", json={"name_ru": "X"}).status_code == 403
    r = move(helper, pid, "out", "1", date=(today() - timedelta(days=1)).isoformat())
    assert r.status_code == 403 and r.json()["code"] == "backdate_forbidden"
    seller = make_user(owner, "seller", ["sales"])
    assert seller.get("/api/stock/products").status_code == 403


def test_delete_product_hides_if_history(owner):
    empty = product(owner, "Пустой")
    assert owner.delete(f"/api/stock/products/{empty}").json() == {"result": "deleted"}
    pid = product(owner)
    move(owner, pid, qty="1", unit_price=100)
    assert owner.delete(f"/api/stock/products/{pid}").json() == {"result": "hidden"}
    names = [p["name_ru"] for p in owner.get("/api/stock/products").json()["products"]]
    assert "Баранина" not in names
    hidden = owner.get("/api/stock/products?include_hidden=true").json()["products"]
    assert hidden[0]["is_active"] is False
    r = move(owner, pid, "out", "1")
    assert r.status_code == 422 and r.json()["code"] == "product_hidden"
