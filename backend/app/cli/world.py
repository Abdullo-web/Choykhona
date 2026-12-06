"""Демо-мир для показа и учёбы (служебная команда demo-world): СТИРАЕТ все чайханы (кроме хозяев программы)
и создаёт 3 «живые» чайханы с разной историей и разным состоянием оплаты в админке:
- «Rohat» (Душанбе) — работает 28 дней, подписка оплачена;
- «Sadbarg» (Худжанд) — работает 21 день, пробный срок кончается через 3 дня, не оплачено;
- «Bahor» (Куляб) — новая, 10 дней, пробный период.
Люди — таджикские имена латиницей, у всех один пароль. Смены — как у настоящих кассиров
(утром открыли и вписали, сколько в кассе; вечером закрыли), сегодня смена открыта. Есть скидки с причинами.
Повторяемо: те же зёрна случайности — те же данные."""
import random
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.orm import Session

from app.cli.commands import create_tenant
from app.cli.demo import generate_demo
from app.cli.enrich import enrich
from app.core.permissions import OWNER
from app.core.security import hash_password
from app.modules.journal.models import LoginLog
from app.modules.money.models import Transaction
from app.modules.platform.models import SubscriptionPayment
from app.modules.sales.models import PAID, Sale
from app.modules.shifts.models import CLOSED, OPEN, ShiftClose
from app.modules.tenants.models import Tenant
from app.modules.users.models import User

PASSWORD = "demo12345678"
PRICE_MONTH = 15000  # 150 сомони в месяц — для записей об оплате в админке

# Внутренние логины генератора (demo.py + enrich.py) → (имя, логин) в каждой чайхане
BASE = ["nigina", "zarina", "farrukh", "husein", "aziz", "sherali", "madina", "sino", "behruz", "khurshed"]
WORLD = [
    {"name": "Rohat", "city": "Душанбе", "address": "ул. Рудаки, 45", "phone": "+992 93 555 10 10", "days": 28,
     "age": 30, "seed": 11, "plan": "paid", "owner": ("Ali", "ali"),
     "staff": ["Omina", "Jonona", "Farukh", "Samir", "Firuz", "Rustam", "Shahlo", "Dilnoza", "Umed", "Parviz"]},
    {"name": "Sadbarg", "city": "Худжанд", "address": "пр. Исмоили Сомони, 12", "phone": "+992 92 777 20 20", "days": 21,
     "age": 23, "seed": 22, "plan": "trial_ending", "owner": ("Samandar", "samandar"),
     "staff": ["Mehrona", "Manizha", "Siyovush", "Daler", "Kamol", "Bakhtiyor", "Nilufar", "Gulnora", "Suhrob", "Zafar"]},
    {"name": "Bahor", "city": "Куляб", "address": "ул. Сомони, 3", "phone": "+992 98 333 30 30", "days": 10,
     "age": 11, "seed": 33, "plan": "trial", "owner": ("Bahora", "bahora"),
     "staff": ["Tahmina", "Muniso", "Sorbon", "Komron", "Ismoil", "Jamshed", "Farzona", "Nozima", "Behzod", "Ilhom"]},
]
DISCOUNT_REASONS = ["Постоянный клиент", "Не хватило денег", "Округлили", "Разрешил владелец"]


def wipe_all(db: Session) -> list[int]:
    """Удаляет ВСЕ чайханы со всеми данными, кроме чайхан хозяев программы (их вход остаётся)."""
    keep_users = [u.id for u in db.scalars(select(User).where(User.is_platform_admin.is_(True)))]
    keep_tenants = sorted({u.tenant_id for u in db.scalars(select(User).where(User.id.in_(keep_users)))})
    if not keep_tenants:
        raise RuntimeError("Нет ни одного хозяина программы — нечего оставлять, остановились.")
    ids = ",".join(map(str, keep_tenants))
    uids = ",".join(map(str, keep_users))
    db.execute(text(f"CREATE TEMP TABLE keep_t ON COMMIT DROP AS SELECT * FROM tenants WHERE id IN ({ids})"))
    db.execute(text(f"CREATE TEMP TABLE keep_u ON COMMIT DROP AS SELECT * FROM users WHERE id IN ({uids})"))
    db.execute(text(f"CREATE TEMP TABLE keep_c ON COMMIT DROP AS SELECT * FROM categories WHERE tenant_id IN ({ids})"))
    db.execute(text("TRUNCATE tenants CASCADE"))
    db.execute(text("INSERT INTO tenants SELECT * FROM keep_t"))
    db.execute(text("INSERT INTO users SELECT * FROM keep_u"))
    db.execute(text("INSERT INTO categories SELECT * FROM keep_c"))
    db.commit()
    return keep_tenants


def _rename(db: Session, tenant: Tenant, names: list[str]) -> None:
    """Сотрудников генератора называем таджикскими именами латиницей; всем — один пароль."""
    users = list(db.scalars(select(User).where(User.tenant_id == tenant.id, User.is_deleted.is_(False))))
    for base, name in zip(BASE, names):
        user = next((u for u in users if u.login_lower == base or u.login_lower.startswith(base)), None)
        if not user:
            continue
        old = user.login_lower
        login = name.lower()
        user.name, user.login, user.login_lower = name, login, login
        db.execute(update(LoginLog).where(LoginLog.tenant_id == tenant.id, LoginLog.login == old).values(login=login))
    for user in users:
        user.password_hash = hash_password(PASSWORD)
        user.token_version += 1
    db.flush()


def _shifts(db: Session, tenant: Tenant, days: int, rng: random.Random) -> int:
    """Смены как у настоящих кассиров: утром открыли (вписали, сколько в кассе), вечером закрыли.
    Должно быть = было + наличные за смену; иногда недостача / излишек с комментарием. Сегодня — открыта."""
    db.execute(delete(ShiftClose).where(ShiftClose.tenant_id == tenant.id))
    tz = ZoneInfo(tenant.timezone)
    today = datetime.now(tz).date()
    cashiers = [u for u in db.scalars(select(User).where(User.tenant_id == tenant.id, User.role != OWNER,
                                                         User.is_deleted.is_(False)))
                if "money.create" in (u.permissions or [])]
    n = 0
    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        opened = datetime.combine(day, time(7, rng.randint(40, 59)), tz)
        closed = datetime.combine(day, time(23, rng.randint(5, 40)), tz)
        opening = rng.choice((100000, 150000, 200000, 250000, 300000))  # 1000–3000 сомони размена
        opener = rng.choice(cashiers)
        if day == today:
            db.add(ShiftClose(tenant_id=tenant.id, status=OPEN, date=day, opened_by=opener.id, opening=opening,
                              created_at=opened))
            n += 1
            continue
        flows = dict(db.execute(select(Transaction.type, func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.tenant_id == tenant.id, Transaction.method == "cash",
            Transaction.created_at >= opened, Transaction.created_at < closed).group_by(Transaction.type)).all())
        expected = opening + int(flows.get("income", 0)) - int(flows.get("expense", 0))
        roll = rng.random()
        diff = 0 if roll < 0.8 else -rng.choice((200, 500, 1000, 2000, 5000)) if roll < 0.95 else rng.choice((300, 1000))
        comment = "" if not diff else rng.choice(
            ("сдача без мелочи", "гость ушёл, не доплатил", "ошиблись со сдачей") if diff < 0 else ("лишняя мелочь",))
        db.add(ShiftClose(tenant_id=tenant.id, status=CLOSED, date=day, opened_by=opener.id, opening=opening,
                          closed_at=closed, author_id=rng.choice(cashiers).id, expected=expected,
                          counted=expected + diff, comment=comment, created_at=opened))
        n += 1
    db.flush()
    return n


def _discounts(db: Session, tenant: Tenant, rng: random.Random) -> int:
    """~4% оплаченных чеков — гостю не хватило: взяли меньше, причина видна в чеке и в «Деньгах»."""
    n = 0
    for sale in db.scalars(select(Sale).where(Sale.tenant_id == tenant.id, Sale.kind == PAID)):
        if rng.random() > 0.04 or sale.total < 3000:
            continue
        cut = min(rng.choice((100, 200, 300, 500, 1000)), sale.total - 1000)
        reason = rng.choice(DISCOUNT_REASONS)
        sale.total -= cut
        sale.discount, sale.discount_reason = cut, reason
        if sale.transaction_id:
            t = db.get(Transaction, sale.transaction_id)
            if t:
                t.amount -= cut
                t.comment = f"скидка {cut / 100:g} сом.: {reason} · {t.comment}"[:200]
        n += 1
    db.flush()
    return n


def _plan(db: Session, tenant: Tenant, spec: dict, admin_id: int | None) -> None:
    """Как чайхана выглядит в админке: оплачено / пробный срок кончается / новая."""
    today = datetime.now(ZoneInfo(tenant.timezone)).date()
    joined = today - timedelta(days=spec["age"])
    tenant.created_at = datetime.combine(joined, time(11, 0), ZoneInfo(tenant.timezone))
    tenant.city, tenant.address, tenant.phone, tenant.whatsapp = spec["city"], spec["address"], spec["phone"], spec["phone"]
    tenant.source, tenant.verify_status = "signup", "approved"
    tenant.verify_sent_at = tenant.created_at
    if spec["plan"] == "paid":
        pay_day = joined + timedelta(days=2)
        until = _add_months(pay_day, 2)
        db.add(SubscriptionPayment(tenant_id=tenant.id, amount=2 * PRICE_MONTH, months=2, method="alif", date=pay_day,
                                   comment="оплата за 2 месяца", paid_until_after=until, author_id=admin_id,
                                   created_at=datetime.combine(pay_day, time(15, 0), ZoneInfo(tenant.timezone))))
        tenant.paid_until, tenant.note = until, "Оплатили сразу за 2 месяца. Довольны, просят отчёт в Telegram."
    elif spec["plan"] == "trial_ending":
        tenant.paid_until, tenant.note = today + timedelta(days=3), "Пробный срок кончается — позвонить, напомнить об оплате."
    else:
        tenant.paid_until, tenant.note = _add_months(joined, 3), "Новая, пробные 3 месяца. Помочь настроить меню."


def _add_months(day: date, months: int) -> date:
    month = day.month - 1 + months
    year, month = day.year + month // 12, month % 12 + 1
    return date(year, month, min(day.day, 28))


def build_world(db: Session) -> list[dict]:
    wipe_all(db)
    admin = db.scalar(select(User).where(User.is_platform_admin.is_(True)).order_by(User.id))
    report = []
    for spec in WORLD:
        rng = random.Random(spec["seed"])
        owner_name, owner_login = spec["owner"]
        tenant = create_tenant(db, spec["name"], owner_name, owner_login, PASSWORD)
        summary = generate_demo(db, tenant, days=spec["days"], seed=spec["seed"])
        enrich(db, tenant, days=spec["days"], seed=spec["seed"] + 1)
        _rename(db, tenant, spec["staff"])
        shifts = _shifts(db, tenant, spec["days"], rng)
        discounts = _discounts(db, tenant, rng)
        _plan(db, tenant, spec, admin.id if admin else None)
        db.commit()
        logins = [u.login for u in db.scalars(select(User).where(User.tenant_id == tenant.id).order_by(User.id))]
        report.append({"name": tenant.name, "days": spec["days"], "sales": summary["sales"], "shifts": shifts,
                       "discounts": discounts, "logins": logins, "plan": spec["plan"], "paid_until": tenant.paid_until})
    return report
