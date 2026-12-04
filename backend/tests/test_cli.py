"""Проверки этапа 14: служебные команды — новая чайхана, сброс пароля, стандартное меню, цены рынка, демо-данные."""
from datetime import timedelta

import pytest
from conftest import new_client
from sqlalchemy import func, select

from app.cli import commands
from app.cli.commands import CommandError
from app.cli.demo import generate_demo
from app.common.time import now_in
from app.modules.menu.models import Dish
from app.modules.stock.repository import StockMoveRepository
from app.modules.tenants.models import Tenant
from app.modules.users.models import User


def today():
    return now_in("Asia/Dushanbe").date()


def test_create_tenant_and_login(owner, db):
    tenant = commands.create_tenant(db, "Чайхана Сафар", "Сафар", "safar", "secret12")
    client = new_client()
    r = client.post("/api/auth/login", json={"login": "safar", "password": "secret12"})
    assert r.status_code == 200 and r.json()["tenant"]["name"] == "Чайхана Сафар"
    assert len(client.get("/api/categories").json()) == 19  # у новой чайханы свои стандартные категории
    assert client.get("/api/users").json()[0]["login"] == "safar"  # и только свои сотрудники
    with pytest.raises(CommandError):
        commands.create_tenant(db, "X", "X", "safar", "secret12")  # логин занят
    with pytest.raises(CommandError):
        commands.pick_tenant(db, None)  # чайхан теперь две — нужно указать номер
    assert commands.pick_tenant(db, tenant.id).name == "Чайхана Сафар"


def test_reset_password_closes_sessions(owner, db):
    assert owner.get("/api/auth/me").status_code == 200
    commands.reset_password(db, "OWNER", "newpass1")
    assert owner.get("/api/auth/me").status_code == 401  # старый вход закрыт
    assert new_client().post("/api/auth/login", json={"login": "owner", "password": "newpass1"}).status_code == 200
    with pytest.raises(CommandError):
        commands.reset_password(db, "nobody", "newpass1")


def test_standard_menu_adds_once(owner, db):
    tenant_id = db.scalar(select(Tenant.id))
    added = commands.standard_menu(db, tenant_id)
    assert added == ["Оши палов", "Шашлык из баранины", "Шашлык из говядины", "Курица гриль ½", "Цыплёнок табака", "Манту (5 шт.)"]
    assert commands.standard_menu(db, tenant_id) == []  # повторно ничего не добавляет
    plov = owner.get("/api/menu/dishes").json()
    assert {d["name_ru"] for d in plov} >= set(added) and all(d["has_recipe"] for d in plov)


def test_market_prices(owner, db):
    tenant_id = db.scalar(select(Tenant.id))
    commands.standard_menu(db, tenant_id)
    rows = commands.market_prices(db, tenant_id, apply=False)
    beef = next(r for r in rows if r[1] == "Говядина")
    assert beef == ("товар", "Говядина", None, 10500)
    commands.market_prices(db, tenant_id, apply=True)
    plov = next(d for d in owner.get("/api/menu/dishes").json() if d["name_ru"] == "Оши палов")
    assert plov["cost"] == 2117 and plov["price"] == 3000  # себестоимость по ценам рынка — как в контексте


def test_demo_data(owner, db):
    tenant = db.scalar(select(Tenant))
    summary = generate_demo(db, tenant, days=10, seed=7)
    assert summary["products"] == 29 and summary["dishes"] == 19 and summary["suppliers"] == 5
    assert summary["guests"] == 3 and summary["staff"] == 5 and summary["sales"] > 300
    # склад нигде не ушёл в минус
    assert min(StockMoveRepository(db).remaining_all(tenant.id).values()) >= 0
    # владелец на месте и входит; Ҳусейн — вне смены
    assert owner.get("/api/auth/me").status_code == 200
    r = new_client().post("/api/auth/login", json={"login": "husein", "password": "demo123"})
    assert r.status_code == 403 and r.json()["code"] == "outside_shift"
    # отчёт, помощник, меню видят данные
    week_ago = (today() - timedelta(days=9)).isoformat()
    report = owner.get(f"/api/reports?date_from={week_ago}&date_to={today().isoformat()}").json()
    assert report["totals"]["checks"] > 300 and report["staff_lunch"]["count"] >= 9 and report["dishes"]
    tips = {t["kind"]: t["data"] for t in owner.get("/api/assistant").json()["tips"]}
    assert "loss" in tips and tips["loss"]["dishes"][0]["name_ru"] == "Кавурдок"
    assert any(i["dear"] == "мясник Далер" for i in tips["cheaper"]["items"])
    assert owner.get("/api/guests").json()["total_debt"] > 0
    assert owner.get(f"/api/journal/logins?date_from={today().isoformat()}&date_to={today().isoformat()}").status_code == 200
    # повторный запуск всё стирает и создаёт заново (не удваивает)
    generate_demo(db, tenant, days=10, seed=7)
    assert len(db.scalars(select(Dish).where(Dish.tenant_id == tenant.id)).all()) == 19
    assert db.scalar(select(User).where(User.login_lower == "owner")) is not None


def test_enrich_adds_only(owner, db):
    from app.cli.enrich import enrich
    from app.modules.kazan.models import KazanBatch
    from app.modules.loyalty.models import LoyaltyCard
    from app.modules.sales.models import Sale

    tenant = db.scalar(select(Tenant))
    generate_demo(db, tenant, days=10, seed=7)
    plov = db.scalar(select(Dish).where(Dish.tenant_id == tenant.id, Dish.name_ru == "Оши палов"))
    plov.cook_writeoff = True
    db.commit()
    sales_before = db.scalar(select(func.count()).select_from(Sale))
    added = enrich(db, tenant, days=10)
    assert added["staff"] == 5 and added["cards"] >= 5 and added["stamps"] > 30 and added["shifts"] >= 8
    assert added["kazans"] >= 8 and added["pay"] >= 10 and added["sales_moved"] > 50
    assert db.scalar(select(func.count()).select_from(Sale)) == sales_before + added["sales_added"]  # ничего не стёрто
    assert db.scalar(select(func.count()).select_from(KazanBatch)) == added["kazans"]
    assert min(StockMoveRepository(db).remaining_all(tenant.id).values()) >= 0
    r = new_client().post("/api/auth/login", json={"login": "madina", "password": "demo123"})
    assert r.status_code in (200, 403)  # официантка есть (может быть вне смены)
    assert owner.get("/api/loyalty/cards").status_code == 200 and owner.get("/api/kazan").json()
    # повторно — без новых сотрудников и карт
    again = enrich(db, tenant, days=10)
    assert "staff" not in again and "cards" not in again and again["sales_added"] == 0 and "logins" not in again
    assert db.scalar(select(func.count()).select_from(LoyaltyCard)) == added["cards"] + 22
