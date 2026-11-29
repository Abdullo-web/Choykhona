"""Категории по умолчанию (раздел 5.12 контекста). Создаются для каждой новой чайханы."""
from app.modules.categories.models import CODE_HALL_REVENUE, CODE_PURCHASE, EXPENSE, INCOME

# (тип, название RU, название TJ, код, системная)
DEFAULT_CATEGORIES: list[tuple[str, str, str, str | None, bool]] = [
    (INCOME, "Выручка зала", "Даромади толор", CODE_HALL_REVENUE, False),
    (INCOME, "Доставка и навынос", "Расонидан ва бурдан", None, False),
    (INCOME, "Банкеты и тои", "Зиёфат ва тӯй", None, False),
    (INCOME, "Прочий доход", "Даромади дигар", None, False),
    (EXPENSE, "Закупка продуктов", "Хариди маҳсулот", CODE_PURCHASE, True),
    (EXPENSE, "Зарплата", "Музди меҳнат", None, False),
    (EXPENSE, "Аренда", "Иҷора", None, False),
    (EXPENSE, "Электричество", "Барқ", None, False),
    (EXPENSE, "Вода", "Об", None, False),
    (EXPENSE, "Вывоз мусора", "Баровардани партов", None, False),
    (EXPENSE, "Интернет и связь", "Интернет ва алоқа", None, False),
    (EXPENSE, "Газ, уголь, дрова", "Газ, ангишт, ҳезум", None, False),
    (EXPENSE, "Ремонт и посуда", "Таъмир ва зарф", None, False),
    (EXPENSE, "Пожарная безопасность", "Бехатарии сӯхтор", None, False),
    (EXPENSE, "Милиция и охрана", "Милиса ва посбонӣ", None, False),
    (EXPENSE, "СЭС и санитария", "СЭС ва беҳдошт", None, False),
    (EXPENSE, "Налоги и патент", "Андоз ва патент", None, False),
    (EXPENSE, "Прочие коммунальные", "Дигар хизматрасониҳои коммуналӣ", None, False),
    (EXPENSE, "Прочий расход", "Хароҷоти дигар", None, False),
]
