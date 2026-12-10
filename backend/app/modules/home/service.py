"""Главная: собирает итоги дня, балансы, долги, сроки, остатки и последние операции —
каждый блок только при наличии права. Расчёты берутся из своих разделов, здесь не повторяются."""
from sqlalchemy.orm import Session

from app.core.business_dates import today_for
from app.core.dependencies import has_permission
from app.modules.guests import service as guests
from app.modules.home.schemas import DayTotals, HomeOut, SetupOut
from app.modules.money import service as money
from app.modules.money.repository import TransactionRepository
from app.modules.stock import service as stock
from app.modules.suppliers import service as suppliers
from app.modules.users.models import User

STOCK_PERMISSIONS = ("stock.move", "stock.prices", "stock.delete", "products.create", "products.edit", "products.delete")


def setup_steps(db: Session, tenant_id: int) -> SetupOut:
    """Что новая чайхана уже сделала. Всё сделано — блок «Первые шаги» больше не показываем."""
    from sqlalchemy import exists, select

    from app.core.permissions import OWNER
    from app.modules.menu.models import Dish
    from app.modules.sales.models import Sale
    from app.modules.shifts.models import ShiftClose
    from app.modules.stock.models import IN, StockMove

    has = lambda q: bool(db.scalar(select(exists(q))))  # noqa: E731
    return SetupOut(
        dishes=has(select(Dish.id).where(Dish.tenant_id == tenant_id, Dish.is_active.is_(True))),
        stock=has(select(StockMove.id).where(StockMove.tenant_id == tenant_id, StockMove.type == IN)),
        staff=has(select(User.id).where(User.tenant_id == tenant_id, User.role != OWNER, User.is_deleted.is_(False))),
        shift=has(select(ShiftClose.id).where(ShiftClose.tenant_id == tenant_id)),
        sale=has(select(Sale.id).where(Sale.tenant_id == tenant_id)),
    )


def home(db: Session, actor: User) -> HomeOut:
    can = lambda p: has_permission(actor, p)  # noqa: E731
    today = today_for(actor)

    totals = None
    if can("money.view_all") or can("reports"):
        raw = TransactionRepository(db).totals(actor.tenant_id, today, today)
        income, expense = raw.get("income", (0, 0))[0], raw.get("expense", (0, 0))[0]
        totals = DayTotals(income=income, expense=expense, profit=income - expense)

    sees_stock = any(can(p) for p in STOCK_PERMISSIONS)
    low = None
    if sees_stock:
        low = [p for p in stock.overview(db, actor, include_hidden=False).products if p.low]

    sees_money = can("money.create") or can("money.view_all")
    setup = setup_steps(db, actor.tenant_id) if can("users") else None
    if setup and all(setup.model_dump().values()):
        setup = None  # всё сделано — «Первые шаги» не нужны
    return HomeOut(
        today=totals,
        balances=money.balances(db, actor) if can("reports") else None,
        supplier_debt=suppliers.list_suppliers(db, actor, False).total_debt if can("suppliers") else None,
        guest_debt=guests.list_guests(db, actor, False).total_debt if can("guest_debts") else None,
        expiring=stock.expiring(db, actor) if sees_stock else None,
        low_stock=low,
        recent=money.recent_records(db, actor) if sees_money else None,
        recent_is_mine=not can("money.view_all"),
        setup=setup,
    )
