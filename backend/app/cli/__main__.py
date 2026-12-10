"""Служебные команды владельца. Запуск в Docker:
    docker compose exec backend python -m app.cli <команда>
Команды: create-tenant, users, reset-password, demo, demo-world, standard-menu, market-prices (подробно: --help)."""
import argparse
import getpass
import sys

from app.cli import commands
from app.cli.commands import CommandError
from app.database import SessionLocal


def _demo(module: str, *names):
    """Генератор демо живёт только на компьютере разработчика (в git его нет)."""
    import importlib

    try:
        mod = importlib.import_module(module)
    except ModuleNotFoundError:
        raise CommandError("Генератор демо есть только на компьютере разработчика.") from None
    return tuple(getattr(mod, n) for n in names)


def money(dirams):
    return "—" if dirams is None else f"{dirams / 100:,.2f}".replace(",", " ").replace(".", ",")


def ask_password(given: str | None) -> str:
    if given:
        return given
    first = getpass.getpass("Новый пароль: ")
    if first != getpass.getpass("Ещё раз: "):
        raise CommandError("Пароли не совпали.")
    return first


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="Служебные команды «Чайхана CRM»")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("create-tenant", help="новая чайхана-подписчик и её владелец")
    p.add_argument("--name", required=True, help="название чайханы")
    p.add_argument("--owner", required=True, help="имя владельца")
    p.add_argument("--login", required=True)
    p.add_argument("--password", help="если не указать — спросит")

    p = sub.add_parser("make-admin", help="сделать логин хозяином программы (панель всех чайхан)")
    p.add_argument("login")
    p.add_argument("--remove", action="store_true", help="убрать права хозяина программы")

    p = sub.add_parser("users", help="список логинов")
    p.add_argument("--tenant", type=int, help="номер чайханы")

    p = sub.add_parser("reset-password", help="новый пароль по логину (все входы этого человека закрываются)")
    p.add_argument("login")
    p.add_argument("--password", help="если не указать — спросит")

    p = sub.add_parser("demo", help="демо-данные для презентации (СТИРАЕТ всё, кроме владельцев)")
    p.add_argument("--tenant", type=int)
    p.add_argument("--days", type=int, default=20, help="10–30 дней, по умолчанию 20")
    p.add_argument("--yes", action="store_true", help="не спрашивать подтверждение")
    p.add_argument("--no-backup", action="store_true", help="не делать резервную копию перед стиранием")

    p = sub.add_parser("demo-world", help="СТЕРЕТЬ ВСЕ чайханы и создать 3 демо-чайханы для показа (Rohat, Sadbarg, Bahor)")
    p.add_argument("--yes", action="store_true", help="не спрашивать подтверждение")

    p = sub.add_parser("enrich", help="оживить чайхану: сотрудники, смены, казаны, зарплата, карты гостей (НИЧЕГО не стирает)")
    p.add_argument("--tenant", type=int)
    p.add_argument("--no-backup", action="store_true")

    p = sub.add_parser("standard-menu", help="добавить плов, шашлыки, курицу гриль, табака, манту (ничего не удаляет)")
    p.add_argument("--tenant", type=int)

    p = sub.add_parser("market-prices", help="показать цены рынка Душанбе; с --apply — записать в товары и блюда")
    p.add_argument("--tenant", type=int)
    p.add_argument("--apply", action="store_true")

    args = parser.parse_args(argv)
    with SessionLocal() as db:
        try:
            return run(db, args)
        except CommandError as error:
            print(f"Ошибка: {error}", file=sys.stderr)
            return 1


def run(db, args) -> int:
    if args.command == "create-tenant":
        tenant = commands.create_tenant(db, args.name, args.owner, args.login, ask_password(args.password))
        print(f"Готово: чайхана №{tenant.id} «{tenant.name}», владелец {args.login}. Можно входить на сайте.")

    elif args.command == "make-admin":
        user = commands.make_admin(db, args.login, not args.remove)
        print(f"{user.login} ({user.name}): " + ("хозяин программы — после входа откроется админка (все чайханы, подписки, оплаты, настройки)." if user.is_platform_admin
                                                else "права хозяина программы убраны."))

    elif args.command == "users":
        for u in commands.list_users(db, args.tenant):
            state = "" if u.is_active else " (доступ отключён)"
            print(f"чайхана {u.tenant_id} · {u.login:<16} {u.name} · {u.role}{state}")

    elif args.command == "reset-password":
        user = commands.reset_password(db, args.login, ask_password(args.password))
        print(f"Пароль для {user.login} ({user.name}) изменён. Все его входы закрыты.")

    elif args.command == "demo":
        DEMO_PASSWORD, generate_demo = _demo('app.cli.demo', 'DEMO_PASSWORD', 'generate_demo')

        tenant = commands.pick_tenant(db, args.tenant)
        if not args.yes:
            answer = input(f"Стереть ВСЕ данные чайханы «{tenant.name}» (кроме владельцев) и создать демо? "
                           "Напишите «да»: ")
            if answer.strip().lower() not in ("да", "yes", "ҳа"):
                print("Отменено.")
                return 1
        if not args.no_backup:
            from app.worker import backup_database

            print(f"Резервная копия: {backup_database()}")
        summary = generate_demo(db, tenant, days=args.days)
        print(f"Демо готово за {summary['days']} дней: {summary['sales']} чеков, {summary['purchases']} закупок, "
              f"{summary['products']} товаров, {summary['dishes']} блюд, {summary['suppliers']} поставщиков, "
              f"{summary['guests']} гостя-должника, {summary['loyalty_cards']} карт гостей, "
              f"{summary['staff']} сотрудников (пароль {DEMO_PASSWORD}).")

    elif args.command == "demo-world":
        PASSWORD, build_world = _demo('app.cli.world', 'PASSWORD', 'build_world')

        if not args.yes:
            answer = input("Стереть ВСЕ чайханы со всеми данными (хозяева программы останутся) и создать 3 демо? "
                           "Напишите «да»: ")
            if answer.strip().lower() not in ("да", "yes", "ҳа"):
                print("Отменено.")
                return 1
        from app.worker import backup_database

        print(f"Резервная копия: {backup_database()}")
        for r in build_world(db):
            print(f"«{r['name']}»: {r['days']} дней, {r['sales']} чеков, смен {r['shifts']}, скидок {r['discounts']}, "
                  f"оплата: {r['plan']} до {r['paid_until']}. Логины: {', '.join(r['logins'])}")
        print(f"Пароль у всех: {PASSWORD}")

    elif args.command == "enrich":
        (enrich,) = _demo('app.cli.enrich', 'enrich')

        tenant = commands.pick_tenant(db, args.tenant)
        if not args.no_backup:
            from app.worker import backup_database

            print(f"Резервная копия: {backup_database()}")
        added = enrich(db, tenant)
        print(f"Чайхана «{tenant.name}» — добавлено: " + (", ".join(f"{k} {v}" for k, v in added.items()) or "ничего нового"))

    elif args.command == "standard-menu":
        tenant = commands.pick_tenant(db, args.tenant)
        added = commands.standard_menu(db, tenant.id)
        print("Добавлено: " + ", ".join(added) if added else "Все стандартные блюда уже есть — ничего не добавлено.")

    elif args.command == "market-prices":
        tenant = commands.pick_tenant(db, args.tenant)
        rows = commands.market_prices(db, tenant.id, args.apply)
        if not rows:
            print("Нет товаров и блюд с названиями из списка цен рынка.")
        for kind, name, current, market in rows:
            mark = "" if current == market else "  ←" if not args.apply else "  записано"
            print(f"{kind:<6} {name:<26} сейчас {money(current):>9}   рынок {money(market):>9}{mark}")
        if rows and not args.apply:
            print("\nЧтобы записать цены рынка: python -m app.cli market-prices --apply")
    return 0


if __name__ == "__main__":
    sys.exit(main())
