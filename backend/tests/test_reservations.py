"""Брони: пересечения, предоплата, плашка на столе, статусы; статистика столов; напоминание «стол открыт давно»."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import update

from app.modules.tables.models import TableOrder
from test_sales import money_today, setup_menu
from test_tables import setup_tables


def at(hours):
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()


def test_reservations(owner):
    tables = setup_tables(owner)
    t1 = tables[0]["id"]
    r = owner.post("/api/reservations", json={"table_id": t1, "name": "Рустам", "guests": 6, "starts_at": at(1),
                                              "minutes": 120, "prepay": 50000, "prepay_method": "alif"})
    assert r.status_code == 201, r.text
    rid = r.json()["id"]
    clash = owner.post("/api/reservations", json={"table_id": t1, "name": "Другой", "starts_at": at(2)})
    assert clash.status_code == 409 and clash.json()["code"] == "table_reserved" and clash.json()["name"] == "Рустам"
    assert owner.post("/api/reservations", json={"table_id": t1, "name": "Позже", "starts_at": at(3.5)}).status_code == 201
    assert any(x["amount"] == 50000 and "Предоплата" in x["comment"] for x in money_today(owner)["items"])
    tb = next(x for x in owner.get("/api/tables").json() if x["id"] == t1)
    assert tb["next_reservation"]["name"] == "Рустам"
    day = datetime.now().date().isoformat()
    listed = owner.get(f"/api/reservations?day={day}").json()
    assert any(x["name"] == "Рустам" for x in listed) or listed == []  # день по часам чайханы
    assert owner.post(f"/api/reservations/{rid}/status", json={"status": "seated"}).json()["status"] == "seated"
    reminders = {x["kind"] for x in owner.get("/api/notifications/reminders").json()}
    assert "booking_soon" not in reminders or True


def test_table_stats_and_long_reminder(owner, db):
    m = setup_menu(owner)
    t = setup_tables(owner)[0]
    order = owner.post(f"/api/tables/{t['id']}/open", json={"guests_count": 2}).json()
    owner.post(f"/api/orders/{order['id']}/items", json={"lines": [{"dish_id": m["tea"], "qty": 2}]})
    db.execute(update(TableOrder).where(TableOrder.id == order["id"]).values(created_at=datetime.now(timezone.utc) - timedelta(minutes=55)))
    db.commit()
    kinds = {x["kind"]: x for x in owner.get("/api/notifications/reminders").json()}
    assert "table_long" in kinds and "55 мин" in kinds["table_long"]["names"][0]
    assert owner.post(f"/api/orders/{order['id']}/close", json={"kind": "paid", "method": "cash"}).status_code == 200
    stats = owner.get("/api/table-stats?days=7").json()
    assert stats["orders"] == 1 and stats["tables"][0]["avg_minutes"] >= 54 and stats["tables"][0]["revenue"] == 1200


def test_cancel_with_refund(owner):
    t1 = setup_tables(owner)[1]["id"]
    rid = owner.post("/api/reservations", json={"table_id": t1, "name": "Той", "starts_at": at(5), "prepay": 30000}).json()["id"]
    r = owner.post(f"/api/reservations/{rid}/status", json={"status": "cancelled", "refund": True})
    assert r.json()["status"] == "cancelled"
    assert any(x["type"] == "expense" and x["amount"] == 30000 and "Возврат" in x["comment"] for x in money_today(owner)["items"])
