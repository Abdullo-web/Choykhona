"""Отчёт за период: итоги, по дням, способы оплаты, категории, сотрудники, блюда, часы пик, дни недели, склад.
Обеды персонала не считаются ни в выручку, ни в часы пик, ни в дни недели."""
from collections import defaultdict
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.core.dependencies import has_permission
from app.modules.reports.repository import ReportRepository
from app.modules.reports.schemas import (
    DayRow, DishRow, HourRow, ReportOut, Share, StaffLunch, StaffRow, StockRow, Totals, WeekdayRow,
)
from app.modules.sales.models import CREDIT, STAFF
from app.modules.stock import service as stock
from app.modules.stock.models import IN, WRITEOFF
from app.modules.users.models import User

MAX_DAYS = 366


def _share(part: int, whole: int) -> float:
    return round(part / whole * 100, 1) if whole else 0.0


def build_report(db: Session, actor: User, date_from: date, date_to: date) -> ReportOut:
    if date_from > date_to or (date_to - date_from).days >= MAX_DAYS:
        raise AppError(422, "period_invalid")
    repo = ReportRepository(db, actor.tenant_id, date_from, date_to)

    # --- Деньги: итоги и по дням
    per_day = defaultdict(lambda: {"income": 0, "expense": 0})
    counts = {"income": 0, "expense": 0}
    for day, type_, amount, count in repo.money_by_day():
        per_day[day][type_] += int(amount)
        counts[type_] += int(count)
    income = sum(d["income"] for d in per_day.values())
    expense = sum(d["expense"] for d in per_day.values())
    days = []
    day = date_from
    while day <= date_to:
        d = per_day.get(day, {"income": 0, "expense": 0})
        days.append(DayRow(date=day, income=d["income"], expense=d["expense"], profit=d["income"] - d["expense"]))
        day += timedelta(days=1)

    methods = [Share(key=m, name_ru="", name_tj="", amount=int(a), share=_share(int(a), income))
               for m, a in repo.income_by_method()]
    methods.sort(key=lambda s: -s.amount)

    income_cats, expense_cats = [], []
    for type_, cat_id, ru, tj, amount in repo.by_category():
        whole = income if type_ == "income" else expense
        row = Share(key=str(cat_id), name_ru=ru, name_tj=tj, amount=int(amount), share=_share(int(amount), whole))
        (income_cats if type_ == "income" else expense_cats).append(row)
    income_cats.sort(key=lambda s: -s.amount)
    expense_cats.sort(key=lambda s: -s.amount)

    staff_map = defaultdict(lambda: {"income": 0, "expense": 0})
    for name, type_, amount in repo.by_author():
        staff_map[name][type_] += int(amount)
    staff = sorted((StaffRow(name=n, **v) for n, v in staff_map.items()), key=lambda s: -(s.income + s.expense))

    # --- Продажи: блюда, в долг, обед персонала
    dish_map: dict[int, dict] = {}
    for kind, line in repo.sale_lines():
        if kind == STAFF:
            continue
        entry = dish_map.setdefault(line.dish_id, {"name_ru": line.name_ru, "name_tj": line.name_tj,
                                                   "portions": 0.0, "revenue": 0, "cost": 0})
        entry["portions"] += line.qty * (0.5 if line.half else 1)
        entry["revenue"] += line.line_total
        entry["cost"] += line.cost
    dishes = sorted(
        (DishRow(name_ru=v["name_ru"], name_tj=v["name_tj"], portions=v["portions"], revenue=v["revenue"],
                 profit=v["revenue"] - v["cost"]) for v in dish_map.values()),
        key=lambda d: -d.revenue,
    )

    sales = repo.sales()
    real = [s for s in sales if s.kind != STAFF]
    staff_sales = [s for s in sales if s.kind == STAFF]
    checks = len(real)
    sales_revenue = sum(s.total for s in real)

    # --- Часы пик и дни недели — по часам чайханы
    tz = ZoneInfo(actor.tenant.timezone)
    by_hour = defaultdict(int)
    by_weekday = defaultdict(int)
    for s in real:
        by_hour[s.created_at.astimezone(tz).hour] += 1
        by_weekday[s.date.weekday()] += 1
    top = {h for h, _ in sorted(by_hour.items(), key=lambda x: (-x[1], x[0]))[:3]}
    hours = [HourRow(hour=h, checks=by_hour[h], top=h in top) for h in sorted(by_hour)]
    occurrences = defaultdict(int)  # сколько раз каждый день недели был в периоде
    for d in days:
        occurrences[d.date.weekday()] += 1
    weekdays = [WeekdayRow(weekday=w, avg_checks=round(by_weekday[w] / occurrences[w], 1))
                for w in range(7) if occurrences[w]]

    # --- Склад за период
    stock_map: dict[int, dict] = {}
    for product, type_, qty in repo.stock_by_product():
        entry = stock_map.setdefault(product.id, {"name_ru": product.name_ru, "name_tj": product.name_tj,
                                                  "unit": product.unit, "bought": 0.0, "used": 0.0, "written_off": 0.0})
        field = "bought" if type_ == IN else "written_off" if type_ == WRITEOFF else "used"
        entry[field] += float(qty)
    stock_rows = sorted((StockRow(**v) for v in stock_map.values()), key=lambda r: r.name_ru)

    stock_value = None
    if has_permission(actor, "stock.prices"):
        stock_value = stock.overview(db, actor, include_hidden=False).stock_value

    return ReportOut(
        date_from=date_from, date_to=date_to,
        totals=Totals(income=income, income_count=counts["income"], expense=expense, expense_count=counts["expense"],
                      profit=income - expense, stock_value=stock_value, checks=checks,
                      avg_check=round(sales_revenue / checks) if checks else 0),
        days=days, methods=methods, income_categories=income_cats, expense_categories=expense_cats, staff=staff,
        dishes=dishes, sold_on_credit=sum(s.total for s in real if s.kind == CREDIT),
        staff_lunch=StaffLunch(count=len(staff_sales), cost=sum(s.cost for s in staff_sales)),
        hours=hours, weekdays=weekdays, stock=stock_rows,
    )
