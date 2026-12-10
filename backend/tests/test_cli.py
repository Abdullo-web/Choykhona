"""Проверки этапа 14: служебные команды — новая чайхана, сброс пароля, стандартное меню, цены рынка."""
import pytest
from conftest import new_client
from sqlalchemy import select

from app.cli import commands
from app.cli.commands import CommandError
from app.common.time import now_in
from app.modules.tenants.models import Tenant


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
