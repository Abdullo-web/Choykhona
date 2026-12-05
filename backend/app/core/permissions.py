"""20 прав (галочек) и 5 ролей. Действуют именно галочки, роль только заполняет их по умолчанию."""

# Порядок важен: в таком порядке галочки показываются на сайте.
PERMISSIONS: list[str] = [
    "money.create",      # Записывать доходы и расходы
    "money.view_all",    # Видеть все операции и итоги
    "money.delete",      # Удалять денежные записи
    "stock.move",        # Приход, расход и списание товара
    "stock.prices",      # Видеть цены закупки и стоимость склада
    "stock.delete",      # Удалять движения склада
    "products.create",   # Добавлять товары
    "products.edit",     # Изменять товары
    "products.delete",   # Удалять товары
    "reports",           # Отчёты, прибыль и баланс кассы
    "categories",        # Управлять категориями
    "users",             # Управлять сотрудниками и доступом
    "backdate",          # Записывать и удалять задним числом
    "journal",           # Журнал действий и входов
    "sales",             # Продавать блюда
    "menu",              # Меню и рецепты
    "suppliers",         # Поставщики и долги
    "guest_debts",       # Долги гостей
    "loyalty",           # Карты гостей: виды карт, штампы вручную
    "kitchen",           # Экран кухни: заказы для повара
]
ALL_PERMISSIONS = frozenset(PERMISSIONS)

OWNER = "owner"
ROLES: dict[str, list[str]] = {
    OWNER: PERMISSIONS,
    "admin": PERMISSIONS,
    "manager": [
        "money.create", "money.view_all", "stock.move", "stock.prices", "products.create",
        "products.edit", "categories", "sales", "menu", "suppliers", "guest_debts", "loyalty", "kitchen",
    ],
    "helper": ["money.create", "stock.move", "products.create", "sales"],
    "user": ["money.create", "sales"],
}


def sort_permissions(perms) -> list[str]:
    """Убирает неизвестные и повторы, сортирует в стандартном порядке."""
    chosen = set(perms)
    return [p for p in PERMISSIONS if p in chosen]


def effective_permissions(role: str, perms) -> list[str]:
    """Права, которые реально действуют. У владельца — всегда все."""
    return PERMISSIONS if role == OWNER else sort_permissions(perms)


def is_custom(role: str, perms) -> bool:
    """True, если галочки отличаются от стандартных для роли (на сайте пометка ✎)."""
    return set(effective_permissions(role, perms)) != set(ROLES[role])
