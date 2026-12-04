"""Выгрузка в Excel за период: одна книга, несколько листов.
Каждый лист — только если у сотрудника есть право его видеть. Суммы — в сомони (числа, можно считать в Excel)."""
from datetime import date
from io import BytesIO
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.dependencies import has_permission
from app.modules.guests import service as guests
from app.modules.guests.service import lines_text
from app.modules.money.models import Transaction
from app.modules.reports.service import build_report
from app.modules.sales.models import CREDIT, STAFF, Sale
from app.modules.stock import service as stock
from app.modules.suppliers import service as suppliers
from app.modules.suppliers.service import UNIT_RU, UNIT_TJ
from app.modules.users.models import User

MONEY = '#,##0.00'
QTY = '#,##0.###'
HEAD_FILL = PatternFill("solid", fgColor="15803D")
HEAD_FONT = Font(bold=True, color="FFFFFF")
TITLE_FONT = Font(bold=True, size=14)

METHODS = {
    "ru": {"cash": "Наличные", "alif": "Алиф", "dc": "Душанбе Сити", "km": "Корти Милли", "other": "Другое"},
    "tj": {"cash": "Нақд", "alif": "Алиф", "dc": "Душанбе Сити", "km": "Корти Миллӣ", "other": "Дигар"},
}
WEEKDAYS = {"ru": ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"], "tj": ["Дш", "Сш", "Чш", "Пш", "Ҷм", "Шн", "Яш"]}

T = {
    "ru": {
        "summary": "Сводка", "days": "По дням", "checks": "Чеки", "dishes": "Блюда", "money": "Деньги", "stock": "Склад",
        "moves": "Движение склада", "suppliers": "Поставщики", "guests": "Долги гостей", "staff": "Сотрудники",
        "period": "Период", "income": "Доход", "expense": "Расход", "profit": "Прибыль", "checks_n": "Чеков",
        "avg_check": "Средний чек", "stock_value": "Стоимость склада", "on_credit": "Продано в долг",
        "staff_lunch": "Обеды персонала, шт.", "staff_lunch_cost": "Обеды персонала (продукты), сом.", "methods": "Способы оплаты", "income_cat": "Доходы по категориям",
        "expense_cat": "Расходы по категориям", "amount": "Сумма, сом.", "share": "Доля, %", "date": "Дата",
        "time": "Время", "no": "№", "kind": "Вид", "method": "Способ оплаты", "guest": "Гость", "author": "Кто записал",
        "items": "Состав", "total": "Сумма, сом.", "cost": "Себестоимость, сом.", "comment": "Комментарий",
        "paid": "Оплачен", "credit": "В долг", "staff_kind": "Обед персонала", "dish": "Блюдо", "portions": "Порций",
        "revenue": "Выручка, сом.", "type": "Тип", "category": "Категория", "product": "Товар", "unit": "Ед.",
        "remaining": "Остаток", "min_qty": "Минимум", "low": "Мало", "last_price": "Последняя цена, сом.",
        "value": "Стоимость, сом.", "bought": "Пришло", "used": "Ушло в блюда", "written_off": "Списано",
        "name": "Название", "phone": "Телефон", "debt": "Долг, сом.", "debt_since": "Долг с", "last_purchase": "Последняя закупка",
        "yes": "да", "employee": "Сотрудник", "weekday": "День недели", "hour": "Час", "title": "Отчёт",
        "persons": "Гостей", "count": "Записей",
    },
    "tj": {
        "summary": "Хулоса", "days": "Аз рӯи рӯзҳо", "checks": "Чекҳо", "dishes": "Хӯрокҳо", "money": "Пул", "stock": "Анбор",
        "moves": "Ҳаракати анбор", "suppliers": "Таъминкунандагон", "guests": "Қарзи меҳмонон", "staff": "Кормандон",
        "period": "Давра", "income": "Даромад", "expense": "Хароҷот", "profit": "Фоида", "checks_n": "Чекҳо",
        "avg_check": "Чеки миёна", "stock_value": "Арзиши анбор", "on_credit": "Ба қарз фурӯхта шуд",
        "staff_lunch": "Хӯроки кормандон, дона", "staff_lunch_cost": "Хӯроки кормандон (маҳсулот), сом.", "methods": "Тарзи пардохт", "income_cat": "Даромад аз рӯи категорияҳо",
        "expense_cat": "Хароҷот аз рӯи категорияҳо", "amount": "Маблағ, сом.", "share": "Ҳисса, %", "date": "Сана",
        "time": "Вақт", "no": "№", "kind": "Намуд", "method": "Тарзи пардохт", "guest": "Меҳмон", "author": "Кӣ навишт",
        "items": "Таркиб", "total": "Маблағ, сом.", "cost": "Арзиши аслӣ, сом.", "comment": "Шарҳ",
        "paid": "Пардохт шуд", "credit": "Ба қарз", "staff_kind": "Хӯроки кормандон", "dish": "Хӯрок", "portions": "Порсия",
        "revenue": "Даромад, сом.", "type": "Намуд", "category": "Категория", "product": "Мол", "unit": "Воҳ.",
        "remaining": "Бақия", "min_qty": "Ҳадди ақал", "low": "Кам", "last_price": "Нархи охирин, сом.",
        "value": "Арзиш, сом.", "bought": "Омад", "used": "Ба хӯрок рафт", "written_off": "Хориҷ шуд",
        "name": "Ном", "phone": "Телефон", "debt": "Қарз, сом.", "debt_since": "Қарз аз", "last_purchase": "Хариди охирин",
        "yes": "ҳа", "employee": "Корманд", "weekday": "Рӯзи ҳафта", "hour": "Соат", "title": "Ҳисобот",
        "persons": "Меҳмонон", "count": "Сабтҳо",
    },
}


def som(dirams: int | None) -> float | None:
    return None if dirams is None else round(dirams / 100, 2)


def _dmy(d: date | None) -> str:
    return d.strftime("%d.%m.%Y") if d else ""


def _table(ws: Worksheet, headers: list[str], rows: list[list], formats: dict[int, str] | None = None,
           start_row: int = 1) -> int:
    """Шапка зелёная, фильтр, закреплённая шапка, ширина колонок по содержимому. Возвращает следующую свободную строку."""
    formats = formats or {}
    for col, text in enumerate(headers, 1):
        cell = ws.cell(row=start_row, column=col, value=text)
        cell.fill, cell.font = HEAD_FILL, HEAD_FONT
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    for r, row in enumerate(rows, start_row + 1):
        for col, value in enumerate(row, 1):
            cell = ws.cell(row=r, column=col, value=value)
            if col in formats:
                cell.number_format = formats[col]
    if start_row == 1:
        ws.freeze_panes = "A2"
        if rows:
            ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(rows) + 1}"
    _widths(ws)
    return start_row + len(rows) + 2


def _widths(ws: Worksheet) -> None:
    for col in ws.columns:
        longest = max((len(str(c.value)) for c in col if c.value is not None), default=8)
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(max(longest + 2, 9), 60)


def _section(ws: Worksheet, row: int, title: str) -> int:
    ws.cell(row=row, column=1, value=title).font = Font(bold=True, size=12)
    return row + 1


def build_workbook(db: Session, actor: User, date_from: date, date_to: date, lang: str = "ru") -> bytes:
    lang = lang if lang in T else "ru"
    t, methods = T[lang], METHODS[lang]
    nm = (lambda ru, tj: tj or ru) if lang == "tj" else (lambda ru, tj: ru)
    rep = build_report(db, actor, date_from, date_to)  # проверяет период и право «Отчёты»
    tz = ZoneInfo(actor.tenant.timezone)
    wb = Workbook()

    # --- Сводка
    ws = wb.active
    ws.title = t["summary"]
    ws["A1"] = f"{t['title']}: {actor.tenant.name}"
    ws["A1"].font = TITLE_FONT
    ws["A2"] = f"{t['period']}: {_dmy(date_from)} — {_dmy(date_to)}"
    tot = rep.totals
    rows = [[t["income"], som(tot.income)], [t["expense"], som(tot.expense)], [t["profit"], som(tot.profit)],
            [t["checks_n"], tot.checks], [t["avg_check"], som(tot.avg_check)], [t["on_credit"], som(rep.sold_on_credit)],
            [t["staff_lunch"], rep.staff_lunch.count], [t["staff_lunch_cost"], som(rep.staff_lunch.cost)]]
    if tot.stock_value is not None:
        rows.append([t["stock_value"], som(tot.stock_value)])
    row = 4
    for label, value in rows:
        ws.cell(row=row, column=1, value=label).font = Font(bold=True)
        cell = ws.cell(row=row, column=2, value=value)
        if isinstance(value, float) or label in (t["on_credit"],):
            cell.number_format = MONEY
        row += 1
    row += 1
    for title, items in ((t["methods"], rep.methods), (t["income_cat"], rep.income_categories),
                         (t["expense_cat"], rep.expense_categories)):
        if not items:
            continue
        row = _section(ws, row, title)
        row = _table(ws, ["", t["amount"], t["share"]],
                     [[nm(s.name_ru, s.name_tj), som(s.amount), s.share] for s in items], {2: MONEY}, start_row=row)
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 18

    # --- По дням
    ws = wb.create_sheet(t["days"])
    _table(ws, [t["date"], t["income"], t["expense"], t["profit"]],
           [[d.date, som(d.income), som(d.expense), som(d.profit)] for d in rep.days],
           {1: "DD.MM.YYYY", 2: MONEY, 3: MONEY, 4: MONEY})

    # --- Чеки
    sales = db.scalars(
        select(Sale).options(selectinload(Sale.lines))
        .where(Sale.tenant_id == actor.tenant_id, Sale.date >= date_from, Sale.date <= date_to)
        .order_by(Sale.date, Sale.id)
    ).all()
    kinds = {CREDIT: t["credit"], STAFF: t["staff_kind"]}
    ws = wb.create_sheet(t["checks"])
    _table(ws, [t["no"], t["date"], t["time"], t["kind"], t["method"], t["total"], t["cost"], t["guest"],
                t["persons"], t["items"], t["author"], t["comment"]],
           [[s.id, s.date, s.created_at.astimezone(tz).strftime("%H:%M"), kinds.get(s.kind, t["paid"]),
             methods.get(s.method, "") if s.method else "", som(s.total), som(s.cost),
             s.guest.name if s.guest else "", s.guests_count, lines_text(s, lang), s.author.name, s.comment]
            for s in sales],
           {2: "DD.MM.YYYY", 6: MONEY, 7: MONEY})

    # --- Блюда
    ws = wb.create_sheet(t["dishes"])
    _table(ws, [t["dish"], t["portions"], t["revenue"], t["profit"]],
           [[nm(d.name_ru, d.name_tj), d.portions, som(d.revenue), som(d.profit)] for d in rep.dishes],
           {2: QTY, 3: MONEY, 4: MONEY})

    # --- Деньги (каждая запись) — только кто видит все деньги
    if has_permission(actor, "money.view_all"):
        txs = db.scalars(select(Transaction).where(
            Transaction.tenant_id == actor.tenant_id, Transaction.date >= date_from, Transaction.date <= date_to)
            .order_by(Transaction.date, Transaction.id)).all()
        ws = wb.create_sheet(t["money"])
        _table(ws, [t["date"], t["type"], t["category"], t["amount"], t["method"], t["author"], t["comment"]],
               [[x.date, t["income"] if x.type == "income" else t["expense"],
                 nm(x.category.name_ru, x.category.name_tj),
                 som(x.amount) if x.type == "income" else -som(x.amount),
                 methods.get(x.method, x.method), x.author.name, x.comment] for x in txs],
               {1: "DD.MM.YYYY", 4: MONEY})

    # --- Сотрудники
    if rep.staff:
        ws = wb.create_sheet(t["staff"])
        _table(ws, [t["employee"], t["income"], t["expense"]],
               [[s.name, som(s.income), som(s.expense)] for s in rep.staff], {2: MONEY, 3: MONEY})

    # --- Склад: остатки сейчас + движение за период
    units = UNIT_TJ if lang == "tj" else UNIT_RU
    overview = stock.overview(db, actor, include_hidden=False)
    prices = stock.sees_prices(actor)
    ws = wb.create_sheet(t["stock"])
    heads = [t["product"], t["unit"], t["remaining"], t["min_qty"], t["low"]]
    if prices:
        heads += [t["last_price"], t["value"]]
    rows = []
    for p in overview.products:
        r = [nm(p.name_ru, p.name_tj), units.get(p.unit, p.unit), p.remaining, p.min_qty, t["yes"] if p.low else ""]
        if prices:
            r += [som(p.last_price), som(p.value)]
        rows.append(r)
    _table(ws, heads, rows, {3: QTY, 4: QTY, 6: MONEY, 7: MONEY})
    if rep.stock:
        ws = wb.create_sheet(t["moves"])
        _table(ws, [t["product"], t["unit"], t["bought"], t["used"], t["written_off"]],
               [[nm(s.name_ru, s.name_tj), units.get(s.unit, s.unit), s.bought, s.used, s.written_off] for s in rep.stock],
               {3: QTY, 4: QTY, 5: QTY})

    # --- Долги
    if has_permission(actor, "suppliers"):
        lst = suppliers.list_suppliers(db, actor, include_hidden=False)
        ws = wb.create_sheet(t["suppliers"])
        _table(ws, [t["name"], t["phone"], t["debt"], t["debt_since"], t["last_purchase"], t["comment"]],
               [[s.name, s.phone, som(s.debt), s.debt_since, s.last_purchase, s.comment] for s in lst.suppliers],
               {3: MONEY, 4: "DD.MM.YYYY", 5: "DD.MM.YYYY"})
    if has_permission(actor, "guest_debts"):
        lst = guests.list_guests(db, actor, include_hidden=False)
        ws = wb.create_sheet(t["guests"])
        _table(ws, [t["name"], t["phone"], t["debt"], t["debt_since"]],
               [[g.name, g.phone, som(g.debt), g.debt_since] for g in lst.guests if g.debt != 0],
               {3: MONEY, 4: "DD.MM.YYYY"})

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def filename(actor: User, date_from: date, date_to: date) -> str:
    period = _dmy(date_from) if date_from == date_to else f"{_dmy(date_from)}-{_dmy(date_to)}"
    return f"{actor.tenant.name} {period}.xlsx"


