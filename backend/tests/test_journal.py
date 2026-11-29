"""Проверки этапа 12: журнал действий — записи по всем разделам, «чью запись удалили», изменения сотрудника,
«только удаления и изменения», права, разделение чайхан."""
from conftest import new_client

from app.common.time import now_in


def today():
    return now_in("Asia/Dushanbe").date().isoformat()


def actions(client, changes_only=False):
    r = client.get(f"/api/journal/actions?date_from={today()}&date_to={today()}&changes_only={str(changes_only).lower()}")
    assert r.status_code == 200, r.text
    return r.json()


def cat(client, name):
    return next(c["id"] for c in client.get("/api/categories").json() if c["name_ru"] == name)


def test_actions_are_logged_with_details(owner):
    cashier_id = owner.post("/api/users", json={"name": "Зарина", "login": "zarina", "password": "pass123", "role": "helper"}).json()["id"]
    cashier = new_client()
    cashier.post("/api/auth/login", json={"login": "zarina", "password": "pass123"})
    rec = cashier.post("/api/money", json={"type": "expense", "amount": 4000, "category_id": cat(cashier, "Вода"), "method": "cash"}).json()
    owner.delete(f"/api/money/{rec['id']}")  # хозяин удалил запись Зарины

    rice = owner.post("/api/stock/products", json={"name_ru": "Рис", "name_tj": "Биринҷ", "unit": "kg"}).json()["id"]
    sid = owner.post("/api/suppliers", json={"name": "мясник"}).json()["id"]
    owner.post("/api/stock/moves", json={"type": "in", "product_id": rice, "qty": "10", "unit_price": 2800,
                                         "supplier_id": sid, "pay_mode": "partial", "paid_now": 10000})
    dish = owner.post("/api/menu/dishes", json={"name_ru": "Плов", "name_tj": "Палав", "section": "plov", "price": 3000,
                                                "recipe": [{"product_id": rice, "qty": "0.2"}]}).json()["id"]
    owner.post("/api/sales", json={"lines": [{"dish_id": dish, "qty": 2}], "kind": "paid", "method": "alif"})
    owner.post("/api/sales", json={"lines": [{"dish_id": dish, "qty": 1}], "kind": "staff"})
    owner.patch(f"/api/users/{cashier_id}", json={"permissions": ["money.create", "sales", "journal"],
                                                  "shift_start": "08:00", "shift_end": "22:00"})
    owner.post("/api/auth/change-password", json={"current_password": "secret1", "new_password": "secret2"})

    log = actions(owner)
    kinds = [a["kind"] for a in log]
    for kind in ("user_create", "money_create", "money_delete", "product_create", "supplier_create",
                 "stock_move_create", "dish_create", "sale_create", "staff_lunch", "user_update", "password_change"):
        assert kind in kinds, kind
    deleted = next(a for a in log if a["kind"] == "money_delete")
    assert deleted["data"]["author"] == "Зарина" and deleted["user_name"] == "Хозяин" and deleted["data"]["amount"] == 4000
    move = next(a for a in log if a["kind"] == "stock_move_create")["data"]
    assert move["supplier"] == "мясник" and move["debt"] == 18000 and move["qty"] == "10"
    sale = next(a for a in log if a["kind"] == "sale_create")["data"]
    assert sale["lines_ru"] == "Плов ×2" and sale["method"] == "alif" and sale["total"] == 6000
    change = next(a for a in log if a["kind"] == "user_update")["data"]["changes"]
    assert change["shift"] == [None, "08:00–22:00"]
    assert change["permissions"]["added"] == ["journal"]
    assert change["permissions"]["removed"] == ["products.create", "stock.move"]
    assert change["permissions"]["count"] == [4, 3]
    assert all(a["ip"] for a in log)  # IP записан


def test_changes_only_filter(owner):
    rec = owner.post("/api/money", json={"type": "income", "amount": 100, "category_id": cat(owner, "Прочий доход"), "method": "cash"}).json()
    owner.delete(f"/api/money/{rec['id']}")
    only = actions(owner, changes_only=True)
    assert [a["kind"] for a in only] == ["money_delete"]


def test_journal_permission_and_isolation(owner, db):
    seller = new_client()
    owner.post("/api/users", json={"name": "Продавец", "login": "seller", "password": "pass123", "role": "user"})
    seller.post("/api/auth/login", json={"login": "seller", "password": "pass123"})
    assert seller.get(f"/api/journal/actions?date_from={today()}&date_to={today()}").status_code == 403
    from app.modules.journal.models import ActionLog
    from app.modules.tenants.models import Tenant
    from app.modules.users.models import User
    other = Tenant(name="Другая")
    db.add(other)
    db.flush()
    stranger = User(tenant_id=other.id, name="Чужой", login="x1", login_lower="x1", password_hash="x", role="owner", permissions=[])
    db.add(stranger)
    db.flush()
    db.add(ActionLog(tenant_id=other.id, user_id=stranger.id, kind="money_create", data={}))
    db.commit()
    assert all(a["user_name"] != "Чужой" for a in actions(owner))
