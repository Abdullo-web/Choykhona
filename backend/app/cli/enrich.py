"""Оживить чайхану (служебная команда enrich): ТОЛЬКО добавляет, ничего не стирает.
- новые сотрудники (повар, официанты, кассир, мангальщик) и оклады всем;
- продажи последних дней распределяются между сменами (утро / вечер), как в настоящей чайхане;
- входы сотрудников на смену; казаны плова (повар); закрытия смены;
- зарплата: начисление за ноябрь, авансы, выдачи (связаны с уже записанными расходами «Зарплата»);
- карты гостей со штампами за настоящие чеки, подарки; «Карта плова», если её нет;
- несколько открытых счетов на столах прямо сейчас.
Повторный запуск не создаёт сотрудников второй раз."""
import random
import secrets
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.cli.demo import CHECKS_PER_DAY, DEMO_PASSWORD, HALF_DISHES, HOURS, METHODS, WEEKEND_BOOST, _pick, _round_up
from app.common.numbers import round_dirams
from app.core.permissions import OWNER, ROLES
from app.core.security import hash_password
from app.modules.categories.models import Category
from app.modules.journal.models import LOGIN_OK, LoginLog
from app.modules.kazan.models import KazanBatch, KazanItem
from app.modules.loyalty.models import JOIN, REDEEM, STAMP, LoyaltyCard, LoyaltyEvent, LoyaltyProgram, LoyaltyProgramDish
from app.modules.menu.models import COMBO, KAZAN, Dish
from app.modules.money.models import Transaction
from app.modules.payroll.models import ACCRUAL, ADVANCE, PAYMENT, PayEntry
from app.modules.sales.models import Sale
from app.modules.shifts.models import ShiftClose
from app.modules.menu.service import usage_per_portion
from app.modules.sales.models import SaleLine
from app.modules.stock.models import IN, SALE, Product, StockMove
from app.modules.stock.repository import StockMoveRepository
from app.modules.suppliers.models import Supplier
from app.modules.tables.models import ACCEPTED, OPEN, STAFF_ITEM, DiningTable, TableOrder, TableOrderItem
from app.modules.tenants.models import Tenant
from app.modules.users.models import User

# (имя, логин, роль, смена, оклад в сомони, кто это)
NEW_STAFF = [
    ("Шерали", "sherali", "helper", ("07:00", "17:00"), 4500, "повар"),
    ("Мадина", "madina", "user", ("10:00", "22:00"), 2500, "официантка"),
    ("Сино", "sino", "user", ("08:00", "17:00"), 2800, "кассир"),
    ("Беҳруз", "behruz", "user", ("16:00", "23:59"), 2500, "официант"),
    ("Хуршед", "khurshed", "helper", ("15:00", "23:59"), 3800, "мангальщик"),
]
OLD_SALARY = {"nigina": 6000, "zarina": 4500, "farrukh": 3500, "husein": 2500, "aziz": 2500}
GUEST_NAMES = ["Фарход", "Бахтиёр", "Мансур", "Шерзод", "Далер", "Рустам", "Зафар", "Комрон", "Сухроб", "Парвиз",
               "Исмоил", "Ҷамшед", "Фирдавс", "Умед", "Хуршед ака", "Саидҷон", "Абдулло", "Нозим", "Муниса", "Шаҳло",
               "Мадина апа", "Гулнора", "Сорбон", "Илҳом", "Тоҳир"]


def _at(tz, day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour % 24, minute), tz)


def enrich(db: Session, tenant: Tenant, days: int = 30, seed: int = 7) -> dict:
    rng = random.Random(seed)
    tz = ZoneInfo(tenant.timezone)
    now = datetime.now(tz)
    today = now.date()
    start = today - timedelta(days=days - 1)
    counts = defaultdict(int)
    owner = db.scalar(select(User).where(User.tenant_id == tenant.id, User.role == OWNER, User.is_deleted.is_(False)))
    users = {u.login_lower: u for u in db.scalars(select(User).where(User.tenant_id == tenant.id, User.is_deleted.is_(False)))}

    # --- 1. Сотрудники
    for name, login, role, shift, salary, _who in NEW_STAFF:
        if login in users:
            continue
        taken = db.scalar(select(User.id).where(User.login_lower == login, User.is_deleted.is_(False)))
        if taken:  # логин занят в другой чайхане — берём с цифрой
            login = f"{login}{tenant.id}"
        u = User(tenant_id=tenant.id, name=name, login=login, login_lower=login, role=role,
                 password_hash=hash_password(DEMO_PASSWORD), permissions=list(ROLES[role]),
                 shift_start=time.fromisoformat(shift[0]), shift_end=time.fromisoformat(shift[1]),
                 salary_month=salary * 100, created_at=_at(tz, start, 8))
        db.add(u)
        users[login] = u
        counts["staff"] += 1
    for login, salary in OLD_SALARY.items():
        if login in users and not users[login].salary_month:
            users[login].salary_month = salary * 100
    db.flush()
    get = lambda login: users.get(login) or next((u for k, u in users.items() if k.startswith(login)), None)  # noqa: E731
    morning = [u for u in (get("sino"), get("madina"), get("farrukh"), get("zarina")) if u]
    evening = [u for u in (get("behruz"), get("madina"), get("nigina"), get("khurshed")) if u]
    demo_authors = {u.id for u in (get("farrukh"), get("zarina"), get("nigina")) if u}

    # --- 1б. Пустые дни (меньше 20 чеков) заполняем обычной работой: закупки утром, чеки, выручка, обед персонала
    counts["sales_added"] = _fill_quiet_days(db, tenant, rng, tz, now, start, users, get, morning, evening)

    # --- 2. Продажи по сменам (только записанные демо-кассирами; ваши собственные не трогаем)
    sales = list(db.scalars(select(Sale).where(Sale.tenant_id == tenant.id, Sale.date >= start)
                            .options(selectinload(Sale.lines)).order_by(Sale.created_at)))
    for s in sales:
        if s.author_id not in demo_authors:
            continue
        local = s.created_at.astimezone(tz)
        author = rng.choice(morning if local.hour < 16 else evening)
        if author.id == s.author_id:
            continue
        s.author_id = author.id
        if s.transaction_id:
            t = db.get(Transaction, s.transaction_id)
            if t:
                t.author_id = author.id
        for m in db.scalars(select(StockMove).where(StockMove.sale_id == s.id, StockMove.type == SALE)):
            m.author_id = author.id
        counts["sales_moved"] += 1

    # --- 3. Входы на смену (один раз: если уже есть — не добавляем)
    new_ids = [u.id for u in (get(x) for x in ("sino", "sherali", "madina", "behruz", "khurshed")) if u]
    logged = db.scalar(select(func.count()).select_from(LoginLog).where(LoginLog.user_id.in_(new_ids))) if new_ids else 0
    for offset in range(days if not logged else 0):
        day = start + timedelta(days=offset)
        for login, hour in (("sino", 7), ("sherali", 6), ("madina", 9), ("behruz", 15), ("khurshed", 14)):
            u = get(login)
            when = _at(tz, day, hour, rng.randint(40, 59))
            if u and when < now:
                db.add(LoginLog(tenant_id=tenant.id, user_id=u.id, login=u.login, result=LOGIN_OK,
                                ip=f"192.168.1.{50 + len(login)}", device=rng.choice(["Android · Chrome", "iPhone · Safari"]),
                                created_at=when))
                counts["logins"] += 1

    # --- 4. Казаны плова (повар Шерали утром), если плов уже «из казана»
    plov = db.scalar(select(Dish).where(Dish.tenant_id == tenant.id, Dish.name_ru == "Оши палов"))
    cook = get("sherali")
    if plov and cook and plov.recipe and plov.cook_writeoff:
        sold_by_day = defaultdict(Decimal)
        for s in sales:
            for line in s.lines:
                if line.dish_id == plov.id:
                    sold_by_day[s.date] += Decimal(line.qty) * (Decimal("0.5") if line.half else 1)
        have = set(db.scalars(select(KazanBatch.date).where(KazanBatch.tenant_id == tenant.id, KazanBatch.dish_id == plov.id)))
        for offset in range(max(0, days - 14), days):
            day = start + timedelta(days=offset)
            when = _at(tz, day, 9, rng.randint(0, 30))
            if day in have or when > now:
                continue
            portions = max(20, int((sold_by_day[day] * Decimal("1.1")).to_integral_value()) // 5 * 5 + 5)
            k = KazanBatch(tenant_id=tenant.id, dish_id=plov.id, date=day, author_id=cook.id, portions=portions,
                           comment="", created_at=when)
            cost = Decimal(0)
            for item in plov.recipe:
                per = item.qty / plov.kazan_portions if plov.recipe_mode == KAZAN and plov.kazan_portions else item.qty
                qty = (per * portions * Decimal(str(round(rng.uniform(0.95, 1.08), 2)))).quantize(
                    Decimal("0.001"), rounding=ROUND_HALF_UP)
                k.items.append(KazanItem(product_id=item.product_id, qty=qty))
                cost += qty * (item.product.last_price or 0)
            k.cost = round_dirams(cost)
            db.add(k)  # склад по этим дням уже списан продажами — движения не создаём
            counts["kazans"] += 1

    # --- 5. Закрытия смены (вечером, кроме сегодня): касса сходится, иногда недостача
    signed_by_day = defaultdict(int)
    for d, type_, amount in db.execute(select(Transaction.date, Transaction.type, Transaction.amount)
                                       .where(Transaction.tenant_id == tenant.id, Transaction.method == "cash")):
        signed_by_day[d] += amount if type_ == "income" else -amount
    db.flush()
    existing_shifts = {sc.date: sc for sc in db.scalars(select(ShiftClose).where(ShiftClose.tenant_id == tenant.id,
                                                                                ShiftClose.date >= start,
                                                                                ShiftClose.status == "closed"))}
    have_shift = set(existing_shifts)
    running = sum(v for d, v in signed_by_day.items() if d < start)
    closers = [u for u in (get("nigina"), get("zarina")) if u]
    for offset in range(days):
        day = start + timedelta(days=offset)
        running += signed_by_day.get(day, 0)
        if day in existing_shifts:  # продажи могли добавиться — «должно быть» пересчитываем, разницу оставляем
            sc = existing_shifts[day]
            diff_old = sc.counted - sc.expected
            sc.expected, sc.counted = running, running + diff_old
        if day >= today or day in have_shift or not closers:
            continue
        roll = rng.random()
        diff = 0 if roll < 0.75 else -rng.choice((500, 1000, 2000, 3500)) if roll < 0.92 else rng.choice((500, 1000))
        db.add(ShiftClose(tenant_id=tenant.id, date=day, author_id=rng.choice(closers).id, expected=running,
                          counted=running + diff, comment="" if not diff else ("недостача" if diff < 0 else "излишек"),
                          created_at=_at(tz, day, 23, rng.randint(5, 40))))
        counts["shifts"] += 1

    # --- 6. Зарплата: начисление за ноябрь; выдачи = уже записанные расходы «Зарплата»; авансы новым
    salary_cat = db.scalar(select(Category).where(Category.tenant_id == tenant.id, Category.name_ru == "Зарплата"))
    month_end = date(today.year, today.month, 1) - timedelta(days=1)
    has_pay = {uid for (uid,) in db.execute(select(PayEntry.user_id).where(PayEntry.tenant_id == tenant.id))}
    for u in users.values():
        if u.role == OWNER or not u.salary_month or u.id in has_pay:
            continue
        db.add(PayEntry(tenant_id=tenant.id, user_id=u.id, kind=ACCRUAL, amount=u.salary_month, date=month_end,
                        comment=f"оклад за {month_end.strftime('%m.%Y')}", author_id=owner.id,
                        created_at=_at(tz, month_end, 20)))
        counts["pay"] += 1
        linked = list(db.scalars(select(Transaction).where(
            Transaction.tenant_id == tenant.id, Transaction.type == "expense", Transaction.comment.like(f"{u.name} ·%"))))
        for t in linked:
            db.add(PayEntry(tenant_id=tenant.id, user_id=u.id, kind=PAYMENT, amount=t.amount, date=t.date,
                            comment=t.comment, method=t.method, transaction_id=t.id, author_id=owner.id,
                            created_at=t.created_at))
            counts["pay"] += 1
        if not linked and salary_cat:
            amount = u.salary_month * 3 // 10
            day = month_end - timedelta(days=10)
            t = Transaction(tenant_id=tenant.id, type="expense", amount=amount, category_id=salary_cat.id, method="cash",
                            date=day, author_id=owner.id, comment=f"{u.name} · аванс", created_at=_at(tz, day, 18))
            db.add(t)
            db.flush()
            db.add(PayEntry(tenant_id=tenant.id, user_id=u.id, kind=ADVANCE, amount=amount, date=day, comment="аванс",
                            method="cash", transaction_id=t.id, author_id=owner.id, created_at=t.created_at))
            counts["pay"] += 1

    # --- 7. Карты гостей и штампы за настоящие чеки
    dishes = {d.name_ru: d for d in db.scalars(select(Dish).where(Dish.tenant_id == tenant.id, Dish.is_active.is_(True)))}
    programs = list(db.scalars(select(LoyaltyProgram).where(LoyaltyProgram.tenant_id == tenant.id,
                                                            LoyaltyProgram.is_active.is_(True))))
    covered = {pd.dish_id for p in programs for pd in p.dishes}
    if plov and plov.id not in covered:
        lunch = dishes.get("Бизнес-ланч")
        p = LoyaltyProgram(tenant_id=tenant.id, name_ru="Карта плова", name_tj="Кортаи палав", stamps_needed=8,
                           reward_ru="9-й плов в подарок", reward_tj="Палави 9-ум — тӯҳфа", reward_dish_id=plov.id,
                           theme="saffron", join_token=secrets.token_urlsafe(16), created_at=_at(tz, start, 9),
                           dishes=[LoyaltyProgramDish(dish_id=plov.id)] + ([LoyaltyProgramDish(dish_id=lunch.id)] if lunch else []))
        db.add(p)
        db.flush()
        programs.append(p)
        counts["programs"] += 1
    tea = dishes.get("Чай зелёный (чайник)")
    if tea and tea.id not in covered and not any(p.name_ru == "Чайная карта" for p in programs):
        p = LoyaltyProgram(tenant_id=tenant.id, name_ru="Чайная карта", name_tj="Кортаи чой", stamps_needed=6,
                           reward_ru="7-й чайник в подарок", reward_tj="Чойники 7-ум — тӯҳфа", reward_dish_id=tea.id,
                           theme="emerald", join_token=secrets.token_urlsafe(16), created_at=_at(tz, start, 9),
                           dishes=[LoyaltyProgramDish(dish_id=tea.id)])
        db.add(p)
        db.flush()
        programs.append(p)
        counts["programs"] += 1
    db.flush()
    program_dishes = {p.id: {pd.dish_id for pd in p.dishes} for p in programs}
    existing_names = set(db.scalars(select(LoyaltyCard.name).where(LoyaltyCard.tenant_id == tenant.id)))
    codes = set(db.scalars(select(LoyaltyCard.code).where(LoyaltyCard.tenant_id == tenant.id)))
    cards_by_program = defaultdict(list)
    for i, name in enumerate(n for n in GUEST_NAMES if n not in existing_names):
        program = programs[i % len(programs)] if programs else None
        if not program:
            break
        while (code := str(rng.randint(100000, 999999))) in codes:
            pass
        codes.add(code)
        joined = _at(tz, start + timedelta(days=rng.randint(0, 6)), rng.randint(10, 20), rng.randint(0, 59))
        card = LoyaltyCard(tenant_id=tenant.id, program_id=program.id, token=secrets.token_urlsafe(16), code=code,
                           name=name, phone=f"+992 9{rng.choice('0235')} {rng.randint(100, 999)} {rng.randint(10, 99)} {rng.randint(10, 99)}",
                           created_at=joined)
        db.add(card)
        cards_by_program[program.id].append(card)
        counts["cards"] += 1
    db.flush()
    for cards in cards_by_program.values():
        for card in cards:
            db.add(LoyaltyEvent(tenant_id=tenant.id, card_id=card.id, kind=JOIN, created_at=card.created_at))
    stamped = set(db.scalars(select(LoyaltyEvent.sale_id).where(LoyaltyEvent.tenant_id == tenant.id,
                                                                LoyaltyEvent.sale_id.is_not(None))))
    need = {p.id: p.stamps_needed * 2 for p in programs}
    for s in sales:
        if s.kind == "staff" or s.id in stamped or rng.random() > 0.3:
            continue
        for pid, ids in program_dishes.items():
            pool = [c for c in cards_by_program.get(pid, []) if c.created_at <= s.created_at]
            halves = sum(line.qty * (1 if line.half else 2) for line in s.lines if line.dish_id in ids)
            if not halves or not pool:
                continue
            card = rng.choice(pool)
            card.halves += halves
            card.total_halves += halves
            card.last_visit_at = s.created_at
            db.add(LoyaltyEvent(tenant_id=tenant.id, card_id=card.id, kind=STAMP, halves=halves, sale_id=s.id,
                                author_id=s.author_id, amount=s.total, created_at=s.created_at))
            counts["stamps"] += 1
            if card.halves >= need[pid] and rng.random() < 0.75:
                card.halves -= need[pid]
                card.rewards += 1
                db.add(LoyaltyEvent(tenant_id=tenant.id, card_id=card.id, kind=REDEEM, halves=need[pid],
                                    author_id=s.author_id, created_at=s.created_at + timedelta(minutes=2)))
                counts["rewards"] += 1
            break

    # --- 8. Открытые счета на столах прямо сейчас (если столы есть и все свободны)
    tables = list(db.scalars(select(DiningTable).where(DiningTable.tenant_id == tenant.id, DiningTable.is_active.is_(True),
                                                       DiningTable.is_deleted.is_(False)).order_by(DiningTable.sort)))
    busy = set(db.scalars(select(TableOrder.table_id).where(TableOrder.tenant_id == tenant.id, TableOrder.status == OPEN)))
    menu = [d for d in dishes.values() if d.section != COMBO]
    waiters = [u for u in (get("madina"), get("behruz")) if u]
    if tables and menu and waiters and not busy:
        for table in rng.sample(tables, min(3, len(tables))):
            when = now - timedelta(minutes=rng.randint(10, 70))
            order = TableOrder(tenant_id=tenant.id, table_id=table.id, status=OPEN, guests_count=rng.randint(2, 6),
                               opened_by=rng.choice(waiters).id, created_at=when)
            for d in rng.sample(menu, min(rng.randint(2, 4), len(menu))):
                order.items.append(TableOrderItem(dish_id=d.id, name_ru=d.name_ru, name_tj=d.name_tj, qty=rng.randint(1, 3),
                                                  unit_price=d.price, source=STAFF_ITEM, status=ACCEPTED,
                                                  added_by=order.opened_by, created_at=when))
            db.add(order)
            counts["open_orders"] += 1

    db.commit()
    return dict(counts)


WEIGHTS_DAY = {"Оши палов": 14, "Шашлык из баранины": 3, "Шашлык из говядины": 2, "Курица гриль ½": 4, "Цыплёнок табака": 3,
               "Манту (5 шт.)": 5, "Шурбо": 6, "Лагман": 6, "Курутоб": 3, "Кавурдок": 2, "Тухмбирён": 2,
               "Салат «Шакароб»": 5, "Самбуса": 6, "Бизнес-ланч": 6}
WEIGHTS_EVENING = {**WEIGHTS_DAY, "Оши палов": 4, "Шашлык из баранины": 14, "Шашлык из говядины": 10, "Бизнес-ланч": 0}


def _fill_quiet_days(db, tenant, rng, tz, now, start, users, get, morning, evening) -> int:
    today = now.date()
    per_day = dict(db.execute(select(Sale.date, func.count()).where(Sale.tenant_id == tenant.id, Sale.date >= start)
                              .group_by(Sale.date)).all())
    # Сегодня день ещё не прошёл: порог — доля от 20 чеков по уже прошедшим часам (иначе утром повторный запуск досыпал бы ещё)
    passed = sum(w for h, w in HOURS.items() if h < now.hour) / sum(HOURS.values())

    def quiet_day(day):
        need = 20 * (passed if day == today else 1)
        return per_day.get(day, 0) < need and (day != today or passed > 0)

    quiet = [start + timedelta(days=i) for i in range((today - start).days + 1) if quiet_day(start + timedelta(days=i))]
    if not quiet or not morning or not evening:
        return 0
    dishes = {d.name_ru: d for d in db.scalars(select(Dish).where(Dish.tenant_id == tenant.id, Dish.is_active.is_(True)))}
    menu_day = {n: w for n, w in WEIGHTS_DAY.items() if n in dishes and w}
    menu_eve = {n: w for n, w in WEIGHTS_EVENING.items() if n in dishes and w}
    if not menu_day:
        return 0
    sale_usage = {n: usage_per_portion(d, for_sale=True) for n, d in dishes.items()}  # что списывает продажа
    full_usage = {n: usage_per_portion(d) for n, d in dishes.items()}  # себестоимость (и для блюд «из казана»)
    moves = StockMoveRepository(db)
    remaining = defaultdict(Decimal, moves.remaining_all(tenant.id))
    cats = {c.name_ru: c.id for c in db.scalars(select(Category).where(Category.tenant_id == tenant.id))}
    suppliers = list(db.scalars(select(Supplier).where(Supplier.tenant_id == tenant.id, Supplier.is_active.is_(True))))
    last_supplier = dict(db.execute(select(StockMove.product_id, func.max(StockMove.supplier_id))
                                    .where(StockMove.tenant_id == tenant.id, StockMove.type == IN).group_by(StockMove.product_id)).all())
    buyer = get("zarina") or morning[0]
    added = 0
    for day in quiet:
        boost = WEEKEND_BOOST if day.weekday() >= 5 else 1
        checks = []
        for _ in range(round(CHECKS_PER_DAY * boost * rng.uniform(0.85, 1.1))):
            hour = _pick(rng, HOURS)
            when = _at(tz, day, hour, rng.randint(0, 59))
            if when > now:
                continue
            weights = menu_eve if hour >= 18 else menu_day
            lines = defaultdict(int)
            for _ in range(rng.choice((1, 1, 2, 2, 3))):
                name = _pick(rng, weights)
                lines[(name, name in HALF_DISHES and rng.random() < 0.15)] += rng.choice((1, 1, 1, 2))
            if "Нон" in dishes:
                lines[("Нон", False)] += rng.choice((0, 1, 2))
            drink = _pick(rng, {"Чай зелёный (чайник)": 8, "Чай чёрный с лимоном": 3, "Вода": 2, None: 3})
            if drink in dishes:
                lines[(drink, False)] += 1
            checks.append((when, {k: v for k, v in lines.items() if v}))
        checks.sort(key=lambda c: c[0])

        # Утром — закупка того, чего на день не хватит
        need = defaultdict(Decimal)
        for _, lines in checks:
            for (name, half), qty in lines.items():
                for p, per in sale_usage[name].values():
                    need[p.id] += per * qty * (Decimal("0.5") if half else 1)
        buy_at = _at(tz, day, 8, rng.randint(0, 40))
        if buy_at < now:
            for pid, want in need.items():
                if remaining[pid] >= want * Decimal("1.3"):
                    continue
                p = db.get(Product, pid)
                qty = _round_up(want * 2 - remaining[pid], p.unit)
                price = p.last_price or 1000
                total = round_dirams(qty * price)
                t = Transaction(tenant_id=tenant.id, type="expense", amount=total, category_id=cats["Закупка продуктов"],
                                method="cash", date=day, author_id=buyer.id, comment=f"{p.name_ru} {qty.normalize()}"[:200],
                                created_at=buy_at)
                db.add(t)
                db.flush()
                supplier_id = last_supplier.get(pid) or (suppliers[0].id if suppliers else None)
                db.add(StockMove(tenant_id=tenant.id, product_id=pid, type=IN, qty=qty, unit_price=price, total=total,
                                 date=day, author_id=buyer.id, supplier_id=supplier_id, paid_amount=total,
                                 transaction_id=t.id, created_at=buy_at))
                remaining[pid] += qty

        # Чеки дня
        for when, lines in checks:
            author = rng.choice(morning if when.hour < 16 else evening)
            sale_lines, total, cost = [], 0, 0
            for (name, half), qty in lines.items():
                d = dishes[name]
                price = d.half_price if half and d.half_price else d.price
                k = Decimal(qty) * (Decimal("0.5") if half and d.half_price else 1)
                line_cost = round_dirams(sum((per * k * (p.last_price or 0) for p, per in full_usage[name].values()), Decimal(0)))
                sale_lines.append(SaleLine(dish_id=d.id, name_ru=d.name_ru, name_tj=d.name_tj, half=bool(half and d.half_price),
                                           qty=qty, unit_price=price, line_total=price * qty, cost=line_cost))
                total += price * qty
                cost += line_cost
            method = _pick(rng, dict(METHODS))
            text = ", ".join(f"{l.name_ru}{' ½' if l.half else ''} ×{l.qty}" for l in sale_lines)
            t = Transaction(tenant_id=tenant.id, type="income", amount=total, category_id=cats["Выручка зала"], method=method,
                            date=day, author_id=author.id, comment=f"Продажа: {text}"[:200], created_at=when)
            db.add(t)
            db.flush()
            sale = Sale(tenant_id=tenant.id, date=day, author_id=author.id, kind="paid", method=method, total=total, cost=cost,
                        lines=sale_lines, comment="", guests_count=rng.choice((None, 2, 3, 4)), transaction_id=t.id,
                        created_at=when)
            db.add(sale)
            db.flush()
            per_product = defaultdict(Decimal)
            for line in sale_lines:
                for p, per in sale_usage[line.name_ru].values():
                    per_product[p.id] += per * line.qty * (Decimal("0.5") if line.half else 1)
            for pid, qty in per_product.items():
                qty = min(qty.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP), max(remaining[pid], Decimal(0)))
                if qty > 0:
                    db.add(StockMove(tenant_id=tenant.id, product_id=pid, type=SALE, qty=qty, date=day,
                                     author_id=author.id, sale_id=sale.id, created_at=when))
                    remaining[pid] -= qty
            added += 1
        db.flush()
    return added
