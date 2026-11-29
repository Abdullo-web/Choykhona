"""Работа с таблицей категорий. Всё — внутри своей чайханы."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.categories.models import Category


class CategoryRepository:
    def __init__(self, db: Session):
        self.db = db

    def list(self, tenant_id: int, include_hidden: bool) -> list[Category]:
        query = select(Category).where(Category.tenant_id == tenant_id)
        if not include_hidden:
            query = query.where(Category.is_hidden.is_(False))
        return list(self.db.scalars(query))

    def get(self, tenant_id: int, category_id: int) -> Category | None:
        return self.db.scalar(select(Category).where(Category.id == category_id, Category.tenant_id == tenant_id))

    def get_by_code(self, tenant_id: int, code: str) -> Category | None:
        return self.db.scalar(select(Category).where(Category.tenant_id == tenant_id, Category.code == code))

    def next_position(self, tenant_id: int) -> int:
        return (self.db.scalar(select(func.max(Category.position)).where(Category.tenant_id == tenant_id)) or 0) + 1

    def add(self, category: Category) -> Category:
        self.db.add(category)
        self.db.flush()
        return category
