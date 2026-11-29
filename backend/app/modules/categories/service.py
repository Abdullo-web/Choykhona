"""Правила категорий: список по порядку («Прочие…» в конце), создание, изменение, скрытие."""
from sqlalchemy.orm import Session

from app.modules.journal.actions import log_action
from app.common.errors import AppError
from app.modules.categories.defaults import DEFAULT_CATEGORIES
from app.modules.categories.models import Category
from app.modules.categories.repository import CategoryRepository
from app.modules.categories.schemas import CategoryCreate, CategoryUpdate
from app.modules.users.models import User


def seed_default_categories(db: Session, tenant_id: int) -> None:
    """Создаёт стандартные категории для новой чайханы (без commit — вместе с остальным действием)."""
    repo = CategoryRepository(db)
    for position, (type_, ru, tj, code, system) in enumerate(DEFAULT_CATEGORIES, start=1):
        repo.add(Category(tenant_id=tenant_id, type=type_, name_ru=ru, name_tj=tj, code=code,
                          is_system=system, position=position))


def _sort_key(c: Category):
    # «Прочие…» всегда в конце своего списка
    return (c.type, c.name_ru.lower().startswith("проч"), c.position, c.id)


def list_categories(db: Session, actor: User, include_hidden: bool) -> list[Category]:
    return sorted(CategoryRepository(db).list(actor.tenant_id, include_hidden), key=_sort_key)


def create_category(db: Session, actor: User, data: CategoryCreate) -> Category:
    repo = CategoryRepository(db)
    category = repo.add(Category(tenant_id=actor.tenant_id, type=data.type, name_ru=data.name_ru,
                                 name_tj=data.name_tj, position=repo.next_position(actor.tenant_id)))
    log_action(db, actor, "category_create", {"name_ru": category.name_ru, "name_tj": category.name_tj, "type": category.type})
    db.commit()
    return category


def update_category(db: Session, actor: User, category_id: int, data: CategoryUpdate) -> Category:
    category = CategoryRepository(db).get(actor.tenant_id, category_id)
    if not category:
        raise AppError(404, "not_found")
    if data.is_hidden and category.is_system:
        raise AppError(409, "system_category")
    if data.name_ru is not None:
        category.name_ru = data.name_ru
    if data.name_tj is not None:
        category.name_tj = data.name_tj
    if data.is_hidden is not None:
        category.is_hidden = data.is_hidden
    log_action(db, actor, "category_update", {"name_ru": category.name_ru, "name_tj": category.name_tj, "hidden": category.is_hidden})
    db.commit()
    return category
