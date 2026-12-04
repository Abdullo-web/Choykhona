"""Демо-данные для презентации (служебная команда 2): стирает всё в чайхане, кроме владельцев,
и «проживает» N дней: закупки у поставщиков, ~50 чеков в день (днём больше плова, вечером — шашлыка,
в выходные на 35% больше), обед персонала, списания, зарплата, аренда, коммунальные, банкеты,
долги гостей и поставщикам, входы сотрудников. Случайность с «зерном» — результат повторяемый."""
import random
import secrets
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.cli.catalog import DISHES, PRODUCTS
from app.cli.commands import add_dish, add_lunch, ensure_products, som
from app.common.numbers import round_dirams
from app.core.permissions import OWNER, ROLES
from app.core.security import hash_password
from app.modules.categories.models import Category
from app.modules.guests.models import Guest, GuestPayment
from app.modules.journal.models import LOGIN_OK, OUTSIDE_SHIFT, WRONG_PASSWORD, ActionLog, LoginLog
from app.modules.loyalty.models import JOIN, REDEEM, STAMP, LoyaltyCard, LoyaltyEvent, LoyaltyProgram, LoyaltyProgramDish
from app.modules.menu.models import ComboItem, Dish, RecipeItem
from app.modules.inventory.models import Inventory, InventoryLine
from app.modules.payroll.models import PayEntry
from app.modules.shifts.models import ShiftClose
from app.modules.tables.models import DiningTable, TableOrder, TableOrderItem
from app.modules.menu.service import usage_per_portion
from app.modules.money.models import Transaction
from app.modules.sales.models import Sale, SaleLine
from app.modules.stock.models import IN, SALE, WRITEOFF, Product, StockMove
from app.modules.suppliers.models import Supplier, SupplierPayment
from app.modules.tenants.models import Tenant
from app.modules.users.models import User

DEMO_PASSWORD = "demo123"
CHECKS_PER_DAY = 50
WEEKEND_BOOST = 1.35
THOUSANDTH = Decimal("0.001")

# Сотрудники демо: (имя, логин, роль, смена)
STAFF = [("Нигина", "nigina", "admin", ("08:00", "23:59")), ("Зарина", "zarina", "manager", ("09:00", "22:00")),
         ("Фаррух", "farrukh", "helper", ("08:00", "23:00")), ("Ҳусейн", "husein", "user", None),
         ("Азиз", "aziz", "user", ("07:00", "16:00"))]

# Поставщики и что у них покупаем
SUPPLIERS = {
    "мясник Ҷамшед": ["Говядина", "Баранина", "Курдюк", "Курица"],
    "мясник Далер": ["Говядина", "Баранина", "Курдюк", "Курица"],  # мясо дороже на 7% — Помощник заметит
    "Бозори Шоҳмансур · овощи": ["Морковь", "Лук", "Картофель", "Помидоры", "Огурцы", "Чеснок", "Зелень", "Лимоны"],
    "Фирӯз · рис, мука, масло": ["Рис девзира", "Мука", "Масло хлопковое", "Нут", "Сахар", "Соль", "Зира", "Перец",
                                 "Навот", "Салфетки"],
    "Обу Об · напитки и молочное": ["Чай зелёный", "Чай чёрный", "Вода", "Газировка", "Молоко", "Катык", "Яйцо"],
}
DEAR_BUTCHER = "мясник Далер"
GUESTS = [("Рустам", "+992 92 111 22 33"), ("Далер (сосед)", "+992 93 444 55 66"), ("Мансур", "+992 98 777 88 99")]

# Сколько чеков в каждый час (днём и вечером — пики)
HOURS = {9: 2, 10: 3, 11: 5, 12: 9, 13: 10, 14: 7, 15: 3, 16: 2, 17: 3, 18: 6, 19: 9, 20: 8, 21: 5, 22: 2}
METHODS = [("cash", 55), ("alif", 25), ("dc", 12), ("km", 8)]
HALF_DISHES = {"Оши палов", "Шурбо", "Лагман"}


def wipe(db: Session, tenant_id: int) -> None:
    """Стирает всё в чайхане, кроме владельцев и категорий (по порядку, чтобы не нарушить связи)."""
    owners = select(User.id).where(User.tenant_id == tenant_id, User.role == OWNER, User.is_deleted.is_(False))
    tenant_dishes = select(Dish.id).where(Dish.tenant_id == tenant_id)
    programs = select(LoyaltyProgram.id).where(LoyaltyProgram.tenant_id == tenant_id)
    db.execute(delete(ShiftClose).where(ShiftClose.tenant_id == tenant_id))
    db.execute(delete(PayEntry).where(PayEntry.tenant_id == tenant_id))
    invs = select(Inventory.id).where(Inventory.tenant_id == tenant_id)
    db.execute(delete(InventoryLine).where(InventoryLine.inventory_id.in_(invs)))
    db.execute(delete(Inventory).where(Inventory.tenant_id == tenant_id))
    orders = select(TableOrder.id).where(TableOrder.tenant_id == tenant_id)
    db.execute(delete(TableOrderItem).where(TableOrderItem.order_id.in_(orders)))
    db.execute(delete(TableOrder).where(TableOrder.tenant_id == tenant_id))
    db.execute(delete(DiningTable).where(DiningTable.tenant_id == tenant_id))
    for model in (LoyaltyEvent, LoyaltyCard):  # карты гостей — раньше блюд и продаж
        db.execute(delete(model).where(model.tenant_id == tenant_id))
    db.execute(delete(LoyaltyProgramDish).where(LoyaltyProgramDish.program_id.in_(programs)))
    db.execute(delete(LoyaltyProgram).where(LoyaltyProgram.tenant_id == tenant_id))
    db.execute(delete(ComboItem).where(ComboItem.combo_id.in_(tenant_dishes)))  # сначала состав комбо и рецепты
    db.execute(delete(RecipeItem).where(RecipeItem.dish_id.in_(tenant_dishes)))
    for model in (ActionLog, LoginLog, GuestPayment, SupplierPayment, StockMove, Sale, Transaction, Dish, Product,
                  Guest, Supplier):
        db.execute(delete(model).where(model.tenant_id == tenant_id))
    db.execute(delete(User).where(User.tenant_id == tenant_id, User.id.not_in(owners)))
    db.flush()


REGULARS = ["Фарход", "Бахтиёр", "Мансур", "Шерзод", "Далер", "Рустам", "Зафар", "Комрон", "Сухроб", "Парвиз",
            "Исмоил", "Джамшед", "Фирдавс", "Умед", "Хуршед", "Саидджон", "Абдулло", "Нозим", "Муниса", "Шахло",
            "Мадина", "Гулнора"]


class DemoLoyalty:
    """Карты гостей: «Чайная карта» (6 чайников → 7-й в подарок) и «Карта плова» (8 → плов в подарок).
    Постоянные гости приходят с картой примерно в каждом пятом чеке."""

    def __init__(self, db: Session, tenant: Tenant, dishes: dict, rng: random.Random, since: datetime):
        self.db, self.tenant, self.rng = db, tenant, rng
        tea = LoyaltyProgram(
            tenant_id=tenant.id, name_ru="Чайная карта", name_tj="Кортаи чой", stamps_needed=6,
            reward_ru="7-й чайник в подарок", reward_tj="Чойники 7-ум — тӯҳфа",
            reward_dish_id=dishes["Чай зелёный (чайник)"].id, theme="emerald", join_token=secrets.token_urlsafe(16),
            dishes=[LoyaltyProgramDish(dish_id=dishes[n].id) for n in ("Чай зелёный (чайник)", "Чай чёрный с лимоном")])
        plov = LoyaltyProgram(
            tenant_id=tenant.id, name_ru="Карта плова", name_tj="Кортаи палав", stamps_needed=8,
            reward_ru="Плов в подарок", reward_tj="Палав — тӯҳфа", reward_dish_id=dishes["Оши палов"].id,
            theme="saffron", join_token=secrets.token_urlsafe(16),
            dishes=[LoyaltyProgramDish(dish_id=dishes[n].id) for n in ("Оши палов", "Бизнес-ланч")])
        db.add_all([tea, plov])
        db.flush()
        self.dish_ids = {p.id: {d.dish_id for d in p.dishes} for p in (tea, plov)}
        self.need = {tea.id: tea.stamps_needed * 2, plov.id: plov.stamps_needed * 2}
        codes = set()
        self.cards = []
        for i, name in enumerate(REGULARS):
            while (code := str(rng.randint(100000, 999999))) in codes:
                pass
            codes.add(code)
            program = plov if i % 3 == 0 else tea
            card = LoyaltyCard(tenant_id=tenant.id, program_id=program.id, token=secrets.token_urlsafe(16), code=code,
                               name=name, phone=f"+992 93 {rng.randint(100, 999)} {rng.randint(10, 99)} {rng.randint(10, 99)}",
                               created_at=since)
            db.add(card)
            self.cards.append(card)
        db.flush()
        for card in self.cards:
            db.add(LoyaltyEvent(tenant_id=tenant.id, card_id=card.id, kind=JOIN, created_at=since))

    def visit(self, sale: Sale, lines: dict, when: datetime, author: User) -> None:
        if self.rng.random() > 0.2:
            return
        card = self.rng.choice(self.cards)
        ids = self.dish_ids[card.program_id]
        halves = sum(qty * (1 if half else 2) for (name, half), qty in lines.items()
                     if any(line.dish_id in ids and line.name_ru == name for line in sale.lines))
        card.last_visit_at = when
        if not halves:
            return
        card.halves += halves
        card.total_halves += halves
        self.db.add(LoyaltyEvent(tenant_id=self.tenant.id, card_id=card.id, kind=STAMP, halves=halves, sale_id=sale.id,
                                 author_id=author.id, amount=sale.total, created_at=when))
        need = self.need[card.program_id]
        if card.halves >= need and self.rng.random() < 0.7:
            card.halves -= need
            card.rewards += 1
            self.db.add(LoyaltyEvent(tenant_id=self.tenant.id, card_id=card.id, kind=REDEEM, halves=need,
                                     author_id=author.id, created_at=when + timedelta(minutes=1)))


class DemoWorld:
    """Состояние «мира» по ходу дней: остатки, цены, долги."""

    def __init__(self, db: Session, tenant: Tenant, rng: random.Random):
        self.db, self.tenant, self.rng = db, tenant, rng
        self.tz = ZoneInfo(tenant.timezone)
        self.remaining: dict[int, Decimal] = defaultdict(Decimal)
        self.cats = {c.name_ru: c.id for c in db.scalars(select(Category).where(Category.tenant_id == tenant.id))}
        self.counts = defaultdict(int)

    def at(self, day: date, hour: int, minute: int = 0) -> datetime:
        return datetime.combine(day, time(hour % 24, minute), self.tz)

    def money(self, author: User, type_: str, amount: int, category: str, method: str, when: datetime,
              comment: str = "") -> Transaction:
        t = Transaction(tenant_id=self.tenant.id, type=type_, amount=amount, category_id=self.cats[category],
                        method=method, date=when.date(), author_id=author.id, comment=comment[:200], created_at=when)
        self.db.add(t)
        self.counts["money"] += 1
        return t

    def log(self, author: User, kind: str, when: datetime, data: dict, change: bool = False) -> None:
        self.db.add(ActionLog(tenant_id=self.tenant.id, user_id=author.id, kind=kind, is_change=change, data=data,
                              ip="192.168.1.10", created_at=when))


def _round_up(qty: Decimal, unit: str) -> Decimal:
    step = Decimal(1) if unit in ("pcs", "pack", "box", "sack", "g") else Decimal("0.5")
    return (qty / step).to_integral_value(rounding=ROUND_CEILING) * step


def _pick(rng: random.Random, weights: dict):
    return rng.choices(list(weights), weights=list(weights.values()))[0]


def generate_demo(db: Session, tenant: Tenant, days: int = 20, seed: int = 42, now: datetime | None = None) -> dict:
    if not 10 <= days <= 30:
        raise ValueError("days: от 10 до 30")
    rng = random.Random(seed)
    wipe(db, tenant.id)
    world = DemoWorld(db, tenant, rng)
    now = (now or datetime.now(world.tz)).astimezone(world.tz)
    today = now.date()
    start = today - timedelta(days=days - 1)
    owner = db.scalar(select(User).where(User.tenant_id == tenant.id, User.role == OWNER, User.is_deleted.is_(False)))

    # --- Сотрудники (пароль demo123). Ҳусейн — вне смены прямо сейчас.
    off_start = (now + timedelta(hours=2)).replace(minute=0)
    staff = {}
    for name, login, role, shift in STAFF:
        if shift is None:
            shift = (off_start.strftime("%H:%M"), (off_start + timedelta(hours=3)).strftime("%H:%M"))
        user = User(tenant_id=tenant.id, name=name, login=login, login_lower=login, role=role,
                    password_hash=hash_password(DEMO_PASSWORD), permissions=list(ROLES[role]),
                    shift_start=time.fromisoformat(shift[0]), shift_end=time.fromisoformat(shift[1]))
        db.add(user)
        staff[login] = user
    db.flush()
    cashiers = [staff["farrukh"], staff["zarina"], staff["nigina"]]

    # --- Товары, блюда, бизнес-ланч
    products = ensure_products(db, tenant.id, [p[0] for p in PRODUCTS])
    market = {p[0]: som(p[3]) for p in PRODUCTS}
    dishes = {d[0]: add_dish(db, tenant.id, d[0], products) for d in DISHES}
    dishes["Бизнес-ланч"] = add_lunch(db, tenant.id, dishes)
    usage = {name: usage_per_portion(d) for name, d in dishes.items()}
    used_ids = {p.id for u in usage.values() for p, _ in u.values()}

    # --- Поставщики и гости
    suppliers = {name: Supplier(tenant_id=tenant.id, name=name, phone=f"+992 90 {i:03d} 00 0{i}")
                 for i, name in enumerate(SUPPLIERS, start=1)}
    db.add_all(suppliers.values())
    guests = [Guest(tenant_id=tenant.id, name=n, phone=ph) for n, ph in GUESTS]
    db.add_all(guests)
    db.flush()
    supplier_of = {}
    for name, items in SUPPLIERS.items():
        for item in items:
            supplier_of.setdefault(item, []).append(suppliers[name])
    loyalty = DemoLoyalty(db, tenant, dishes, rng, world.at(start, 9))
    debts = defaultdict(int)  # долг каждому поставщику
    guest_debts = defaultdict(int)

    for offset in range(days):
        day = start + timedelta(days=offset)
        is_today = day == today
        weekend = day.weekday() >= 5

        # 1) Чеки дня (сначала решаем, что продадим — чтобы утром закупить достаточно)
        n_checks = round(CHECKS_PER_DAY * (WEEKEND_BOOST if weekend else 1) * rng.uniform(0.85, 1.15))
        checks = []
        for _ in range(n_checks):
            hour = _pick(rng, HOURS)
            when = world.at(day, hour, rng.randint(0, 59))
            if is_today and when > now:
                continue
            lunch_time, evening = 11 <= hour <= 15, hour >= 18
            weights = {"Оши палов": 14 if lunch_time else 4, "Шашлык из баранины": 14 if evening else 3,
                       "Шашлык из говядины": 10 if evening else 2, "Курица гриль ½": 4, "Цыплёнок табака": 3,
                       "Манту (5 шт.)": 5, "Шурбо": 6, "Лагман": 6, "Курутоб": 3, "Кавурдок": 2, "Тухмбирён": 2,
                       "Салат «Шакароб»": 5, "Самбуса": 6, "Бизнес-ланч": 6 if lunch_time else 0}
            lines = defaultdict(int)
            for _ in range(rng.choice((1, 1, 2, 2, 3))):
                name = _pick(rng, weights)
                half = name in HALF_DISHES and rng.random() < 0.15
                lines[(name, half)] += rng.choice((1, 1, 1, 2))
            lines[("Нон", False)] += rng.choice((0, 1, 2))
            drink = _pick(rng, {"Чай зелёный (чайник)": 8, "Чай чёрный с лимоном": 3, "Вода": 2, "Газировка": 2, None: 3})
            if drink:
                lines[(drink, False)] += 1
            lines = {k: v for k, v in lines.items() if v}
            credit = rng.random() < 0.02
            method = None if credit else _pick(rng, dict(METHODS))
            checks.append((when, lines, method, rng.choice(guests) if credit else None))
        checks.sort(key=lambda c: c[0])
        staff_lunch = (world.at(day, 15, 30), {("Лагман" if offset % 2 else "Оши палов", False): 3})
        if is_today and staff_lunch[0] > now:
            staff_lunch = None

        need = defaultdict(Decimal)
        for _, lines, *_ in checks + ([staff_lunch + (None, None)] if staff_lunch else []):
            for (name, half), qty in lines.items():
                for product, per in usage[name].values():
                    need[product.id] += per * qty * (Decimal("0.5") if half else 1)

        # 2) Утренние закупки: на сегодня + запас на 2 дня + минимальный остаток
        morning = world.at(day, 8, rng.randint(0, 50))
        if not (is_today and morning > now):
            for name, product in products.items():
                if product.id not in used_ids:
                    # не из рецептов (навот, салфетки) — один раз в начале; молоко не покупаем вовсе
                    if offset or product.shelf_days:
                        continue
                    need[product.id] = product.min_qty
                days_ahead = 2 if product.shelf_days and product.shelf_days <= 5 else 3
                want = need[product.id] * days_ahead + product.min_qty
                if world.remaining[product.id] >= need[product.id] + product.min_qty:
                    continue
                qty = _round_up(want - world.remaining[product.id], product.unit)
                options = supplier_of[name]
                supplier = options[(offset + len(name)) % len(options)]
                factor = Decimal("1.07") if supplier.name == DEAR_BUTCHER else Decimal(str(round(rng.uniform(0.97, 1.04), 2)))
                price = round_dirams(market[name] * factor)
                total = round_dirams(qty * price)
                roll = rng.random()
                paid = total if roll < 0.7 else total // 2 if roll < 0.9 else 0
                move = StockMove(tenant_id=tenant.id, product_id=product.id, type=IN, qty=qty, unit_price=price,
                                 total=total, date=day, author_id=staff["zarina"].id, supplier_id=supplier.id,
                                 paid_amount=paid, created_at=morning)
                if paid:
                    pay_method = _pick(rng, {"cash": 5, "alif": 3, "dc": 2})
                    t = world.money(staff["zarina"], "expense", paid, "Закупка продуктов", pay_method, morning,
                                    f"{name} {qty.normalize()} · {supplier.name}")
                    db.flush()
                    move.transaction_id = t.id
                db.add(move)
                debts[supplier.id] += total - paid
                world.remaining[product.id] += qty
                product.last_price = price
                world.counts["purchases"] += 1

        # 3) Продажи и обед персонала: чек, строки, выручка, списание по рецептам
        all_sales = [(w, ls, m, g, "paid" if m else "credit") for w, ls, m, g in checks]
        if staff_lunch:
            all_sales.append((staff_lunch[0], staff_lunch[1], None, None, "staff"))
        for when, lines, method, guest, kind in all_sales:
            author = rng.choice(cashiers)
            sale_lines, total, cost = [], 0, 0
            for (name, half), qty in lines.items():
                dish = dishes[name]
                price = dish.half_price if half else dish.price
                line_cost = round_dirams(sum((per * qty * (Decimal("0.5") if half else 1) * (p.last_price or 0)
                                              for p, per in usage[name].values()), Decimal(0)))
                sale_lines.append(SaleLine(dish_id=dish.id, name_ru=dish.name_ru, name_tj=dish.name_tj, half=half,
                                           qty=qty, unit_price=price, line_total=price * qty, cost=line_cost))
                total += price * qty
                cost += line_cost
            sale = Sale(tenant_id=tenant.id, date=day, author_id=author.id, kind=kind, method=method,
                        guest_id=guest.id if guest else None, total=total, cost=cost, lines=sale_lines, comment="",
                        guests_count=rng.choice((None, None, 2, 3, 4)), created_at=when)
            if kind == "paid":
                text = ", ".join(f"{l.name_ru}{' ½' if l.half else ''} ×{l.qty}" for l in sale_lines)
                sale_tx = world.money(author, "income", total, "Выручка зала", method, when, f"Продажа: {text}")
                db.flush()
                sale.transaction_id = sale_tx.id
            elif kind == "credit":
                guest_debts[guest.id] += total
            db.add(sale)
            db.flush()
            if kind != "staff":
                loyalty.visit(sale, lines, when, author)
            per_product = defaultdict(Decimal)
            for (name, half), qty in lines.items():
                for product, per in usage[name].values():
                    per_product[product.id] += per * qty * (Decimal("0.5") if half else 1)
            for product_id, qty in per_product.items():
                qty = min(qty.quantize(THOUSANDTH, rounding=ROUND_HALF_UP), world.remaining[product_id])
                if qty > 0:
                    db.add(StockMove(tenant_id=tenant.id, product_id=product_id, type=SALE, qty=qty, date=day,
                                     author_id=author.id, sale_id=sale.id, created_at=when))
                    world.remaining[product_id] -= qty
            world.counts["sales" if kind != "staff" else "staff_lunches"] += 1

        evening = world.at(day, 22, 40)
        if is_today and evening > now:
            evening = now - timedelta(minutes=5)

        # 4) Списания: зелень и мясо иногда портятся
        if offset % 4 == 3:
            for name, qty, reason in (("Зелень", Decimal(rng.randint(2, 5)), "испортилось"),
                                      ("Говядина", Decimal(str(round(rng.uniform(0.3, 0.8), 1))), "испортилось")):
                product = products[name]
                qty = min(qty, world.remaining[product.id])
                if qty > 0:
                    db.add(StockMove(tenant_id=tenant.id, product_id=product.id, type=WRITEOFF, qty=qty, date=day,
                                     comment=reason, author_id=staff["farrukh"].id, created_at=evening))
                    world.remaining[product.id] -= qty
                    world.log(staff["farrukh"], "stock_move_create", evening, {
                        "type": WRITEOFF, "product_ru": product.name_ru, "product_tj": product.name_tj, "unit": product.unit,
                        "qty": str(qty), "total": None, "supplier": None, "debt": None, "comment": reason})

        # 5) Деньги: зарплата по субботам, аренда 1-го дня, коммунальные, банкеты
        noon = world.at(day, 12, 10)
        if is_today and noon > now:
            noon = now - timedelta(minutes=10)
        expenses = []
        if day.weekday() == 5:
            expenses += [("Зарплата", 70000 + 10000 * i, f"{u.name} · за неделю") for i, u in enumerate(staff.values())]
        if offset == 0:
            world.money(owner, "income", 2000000, "Прочий доход", "cash", world.at(day, 7, 30), "начальная касса")
            expenses += [("Аренда", 500000, "за месяц"), ("Интернет и связь", 15000, ""), ("Налоги и патент", 60000, "патент")]
        if offset % 10 == 5:
            expenses += [("Электричество", 19550, ""), ("Вода", 4000, ""), ("Газ, уголь, дрова", 35000, "уголь")]
        if offset % 7 == 2:
            expenses.append(("Вывоз мусора", 6000, ""))
        if offset % 9 == 4:
            expenses.append(("Ремонт и посуда", rng.choice((4800, 12000, 25000)), "пиалы, чайники"))
        for category, amount, comment in expenses:
            world.money(owner, "expense", amount, category, "cash", noon, comment)
            world.log(owner, "money_create", noon, {"type": "expense", "amount": amount, "category_ru": category,
                                                     "category_tj": category, "method": "cash",
                                                     "date": day.isoformat(), "comment": comment})
        if offset % 8 == 6:
            world.money(owner, "income", rng.choice((150000, 220000, 300000)), "Банкеты и тои", "dc", noon, "предоплата, той")
        if offset % 3 == 1:
            world.money(staff["zarina"], "income", rng.choice((12000, 24000, 36000)), "Доставка и навынос", "alif", noon)

        # 6) Оплаты долгов: поставщикам — раз в 5 дней, гости — иногда
        if offset % 5 == 4:
            for supplier in suppliers.values():
                if debts[supplier.id] > 0:
                    amount = debts[supplier.id] // 2
                    t = world.money(owner, "expense", amount, "Закупка продуктов", "cash", noon,
                                    f"Оплата долга: {supplier.name}")
                    db.flush()
                    db.add(SupplierPayment(tenant_id=tenant.id, supplier_id=supplier.id, amount=amount, method="cash",
                                           date=day, comment=t.comment, author_id=owner.id, transaction_id=t.id,
                                           created_at=noon))
                    debts[supplier.id] -= amount
                    world.log(owner, "supplier_payment", noon, {"name": supplier.name, "amount": amount, "method": "cash"})
        for guest in guests:
            if guest_debts[guest.id] > 0 and rng.random() < 0.1:
                amount = guest_debts[guest.id] // 2
                if amount:
                    t = world.money(owner, "income", amount, "Выручка зала", "cash", noon, f"Долг гостя: {guest.name}")
                    db.flush()
                    db.add(GuestPayment(tenant_id=tenant.id, guest_id=guest.id, amount=amount, method="cash", date=day,
                                        author_id=owner.id, transaction_id=t.id, created_at=noon))
                    guest_debts[guest.id] -= amount

        # 7) Журнал входов: сотрудники приходят на смену; Ҳусейн пытается войти вне смены
        for login, hour in (("farrukh", 8), ("zarina", 9), ("nigina", 10)):
            when = world.at(day, hour, rng.randint(0, 20))
            if not (is_today and when > now):
                db.add(LoginLog(tenant_id=tenant.id, user_id=staff[login].id, login=login, result=LOGIN_OK,
                                ip=f"192.168.1.{20 + len(login)}", device="Android · Chrome", created_at=when))
        if offset in (days - 3, days - 1):
            db.add(LoginLog(tenant_id=tenant.id, user_id=staff["husein"].id, login="husein", result=OUTSIDE_SHIFT,
                            ip="192.168.1.37", device="iPhone · Safari", created_at=world.at(day, 7, 40)))
            db.add(LoginLog(tenant_id=tenant.id, user_id=staff["aziz"].id, login="aziz", result=WRONG_PASSWORD,
                            ip="192.168.1.40", device="Android · Chrome", created_at=world.at(day, 7, 50)))
        db.flush()

    db.commit()
    return {
        "days": days, "staff": len(staff), "products": len(products), "dishes": len(dishes),
        "suppliers": len(suppliers), "guests": len(guests), "purchases": world.counts["purchases"],
        "sales": world.counts["sales"], "staff_lunches": world.counts["staff_lunches"], "money": world.counts["money"],
        "loyalty_cards": len(loyalty.cards),
    }
