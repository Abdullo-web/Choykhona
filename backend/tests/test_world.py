"""Демо-мир: стирает все чайханы, кроме хозяина программы, и создаёт 3 живые чайханы с разной оплатой."""
from sqlalchemy import select

from app.cli.world import PASSWORD, build_world
from app.modules.shifts.models import OPEN, ShiftClose
from app.modules.tenants.models import Tenant
from app.modules.users.models import User
from conftest import new_client


def test_demo_world(owner, db):
    admin = db.scalar(select(User).where(User.login_lower == "owner"))  # владелец из conftest — пусть будет хозяином программы
    admin.is_platform_admin = True
    db.commit()
    report = build_world(db)
    assert [r["name"] for r in report] == ["Rohat", "Sadbarg", "Bahor"]
    assert [r["plan"] for r in report] == ["paid", "trial_ending", "trial"]
    assert report[0]["logins"][0] == "ali" and "omina" in report[0]["logins"] and "bahora" in report[2]["logins"]
    assert all(r["sales"] > 100 and r["discounts"] > 0 for r in report)
    tenants = {t.name for t in db.scalars(select(Tenant))}
    assert {"Rohat", "Sadbarg", "Bahor"} <= tenants and db.scalar(select(User).where(User.login_lower == "owner"))
    assert len(db.scalars(select(ShiftClose).where(ShiftClose.status == OPEN)).all()) == 3  # сегодня смены открыты
    c = new_client()
    assert c.post("/api/auth/login", json={"login": "ali", "password": PASSWORD}).status_code == 200
    cur = c.get("/api/shifts/current").json()
    assert cur["open"] and cur["opening"] >= 100000
