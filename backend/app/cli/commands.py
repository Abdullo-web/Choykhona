"""Служебные команды владельца (раздел 9): новая чайхана, логины, сброс пароля, стандартное меню, цены рынка.
Каждая функция получает сессию базы — так их можно и запускать из терминала, и проверять тестами."""
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.cli.catalog import DISH_BY_NAME, DISHES, LUNCH, PRODUCT_BY_NAME, STANDARD_MENU
from app.core.permissions import OWNER, PERMISSIONS
from app.core.security import hash_password
from app.modules.categories.service import seed_default_categories
from app.modules.menu.models import COMBO, ComboItem, Dish, RecipeItem
from app.modules.stock.models import Product
from app.modules.tenants.models import Tenant
from app.modules.users.models import User
from app.modules.users.schemas import PASSWORD_MIN, validate_login


class CommandError(Exception):
    """Понятная ошибка для терминала."""


def som(value: str) -> int:
    """«1.8» сомони → 180 дирам."""
    return int(Decimal(value) * 100)


def pick_tenant(db: Session, tenant_id: int | None) -> Tenant:
    """Какая чайхана: указанная, или единственная, если на сервере одна."""
    tenants = list(db.scalars(select(Tenant).order_by(Tenant.id)))
    if tenant_id is not None:
        tenant = next((t for t in tenants if t.id == tenant_id), None)
        if not tenant:
            raise CommandError(f"Чайханы с номером {tenant_id} нет.")
        return tenant
    if len(tenants) == 1:
        return tenants[0]
    if not tenants:
        raise CommandError("На сервере ещё нет ни одной чайханы. Откройте сайт и пройдите «Первый запуск».")
    listing = ", ".join(f"{t.id} — {t.name}" for t in tenants)
    raise CommandError(f"Чайхан несколько, укажите --tenant номер. Есть: {listing}")


# ---------- 1. Новая чайхана (подписка) ----------

def create_tenant(db: Session, name: str, owner_name: str, login: str, password: str) -> Tenant:
    try:
        login = validate_login(login)
    except ValueError:
        raise CommandError("Логин: латиница или кириллица и цифры, от 3 символов.") from None
    if len(password) < PASSWORD_MIN:
        raise CommandError(f"Пароль — минимум {PASSWORD_MIN} символов.")
    if db.scalar(select(User).where(User.login_lower == login.lower(), User.is_deleted.is_(False))):
        raise CommandError(f"Логин «{login}» уже занят.")
    tenant = Tenant(name=name.strip() or "Чайхана")
    db.add(tenant)
    db.flush()
    seed_default_categories(db, tenant.id)
    db.add(User(tenant_id=tenant.id, name=owner_name.strip(), login=login, login_lower=login.lower(),
                password_hash=hash_password(password), role=OWNER, permissions=PERMISSIONS))
    db.commit()
    return tenant


def make_admin(db: Session, login: str, on: bool = True) -> User:
    """Хозяин программы видит панель всех чайхан: сроки подписки, включить / отключить, новая чайхана."""
    user = db.scalar(select(User).where(User.login_lower == login.strip().lower(), User.is_deleted.is_(False)))
    if not user:
        raise CommandError(f"Логин «{login}» не найден.")
    user.is_platform_admin = on
    db.commit()
    return user


# ---------- 2. Логины и сброс пароля ----------

def list_users(db: Session, tenant_id: int | None = None) -> list[User]:
    query = select(User).where(User.is_deleted.is_(False)).order_by(User.tenant_id, User.id)
    if tenant_id is not None:
        query = query.where(User.tenant_id == tenant_id)
    return list(db.scalars(query))


def reset_password(db: Session, login: str, password: str) -> User:
    """Новый пароль. Все входы этого человека (на всех телефонах) закрываются."""
    if len(password) < PASSWORD_MIN:
        raise CommandError(f"Пароль — минимум {PASSWORD_MIN} символов.")
    user = db.scalar(select(User).where(User.login_lower == login.strip().lower(), User.is_deleted.is_(False)))
    if not user:
        raise CommandError(f"Логина «{login}» нет. Список логинов: python -m app.cli users")
    user.password_hash = hash_password(password)
    user.token_version += 1
    db.commit()
    return user


# ---------- Товары и блюда из каталога ----------

def ensure_products(db: Session, tenant_id: int, names: list[str], with_prices: bool = False) -> dict[str, Product]:
    """Находит товары по названию, недостающие создаёт (без прихода на склад)."""
    existing = {p.name_ru: p for p in db.scalars(select(Product).where(Product.tenant_id == tenant_id))}
    for name in names:
        if name not in existing:
            ru, tj, unit, price, min_qty, shelf = PRODUCT_BY_NAME[name]
            product = Product(tenant_id=tenant_id, name_ru=ru, name_tj=tj, unit=unit, min_qty=Decimal(min_qty),
                              shelf_days=shelf, last_price=som(price) if with_prices else None)
            db.add(product)
            existing[name] = product
    db.flush()
    return existing


def add_dish(db: Session, tenant_id: int, name: str, products: dict[str, Product]) -> Dish:
    ru, tj, section, price, half, recipe = DISH_BY_NAME[name]
    dish = Dish(tenant_id=tenant_id, name_ru=ru, name_tj=tj, section=section, price=som(price),
                half_price=som(half) if half else None, recipe_mode="portion")
    dish.recipe = [RecipeItem(product=products[p], product_id=products[p].id, qty=Decimal(q)) for p, q in recipe]
    db.add(dish)
    db.flush()
    return dish


def add_lunch(db: Session, tenant_id: int, dishes: dict[str, Dish]) -> Dish:
    ru, tj, price, parts = LUNCH
    lunch = Dish(tenant_id=tenant_id, name_ru=ru, name_tj=tj, section=COMBO, price=som(price), recipe_mode="portion")
    lunch.combo_items = [ComboItem(dish=dishes[n], dish_id=dishes[n].id, qty=q) for n, q in parts]
    db.add(lunch)
    db.flush()
    return lunch


# ---------- 3. Стандартное меню ----------

def standard_menu(db: Session, tenant_id: int) -> list[str]:
    """Добавляет плов, шашлыки, курицу гриль, табака, манту с рецептами. Ничего не удаляет; что уже есть — пропускает."""
    have = set(db.scalars(select(Dish.name_ru).where(Dish.tenant_id == tenant_id)))
    to_add = [n for n in STANDARD_MENU if n not in have]
    needed = sorted({p for n in to_add for p, _ in DISH_BY_NAME[n][5]})
    products = ensure_products(db, tenant_id, needed)
    for name in to_add:
        add_dish(db, tenant_id, name, products)
    db.commit()
    return to_add


# ---------- 4. Цены рынка ----------

def market_prices(db: Session, tenant_id: int, apply: bool) -> list[tuple[str, str, int | None, int]]:
    """Сравнение «сейчас / рынок» для товаров и блюд с такими же названиями. apply — записать цены рынка."""
    rows = []
    for product in db.scalars(select(Product).where(Product.tenant_id == tenant_id).order_by(Product.name_ru)):
        if product.name_ru in PRODUCT_BY_NAME:
            market = som(PRODUCT_BY_NAME[product.name_ru][3])
            rows.append(("товар", product.name_ru, product.last_price, market))
            if apply:
                product.last_price = market
    lunch_ru, _, lunch_price, _ = LUNCH
    dish_prices = {d[0]: (som(d[3]), som(d[4]) if d[4] else None) for d in DISHES} | {lunch_ru: (som(lunch_price), None)}
    for dish in db.scalars(select(Dish).where(Dish.tenant_id == tenant_id).order_by(Dish.name_ru)):
        if dish.name_ru in dish_prices:
            price, half = dish_prices[dish.name_ru]
            rows.append(("блюдо", dish.name_ru, dish.price, price))
            if apply:
                dish.price = price
                if half and dish.half_price is not None:
                    dish.half_price = half
    if apply:
        db.commit()
    return rows

