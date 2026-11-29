"""Работа с таблицей сотрудников. Все выборки списков — только внутри своей чайханы."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.permissions import OWNER
from app.modules.users.models import User


class UserRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, user_id: int) -> User | None:
        return self.db.get(User, user_id)

    def get_in_tenant(self, tenant_id: int, user_id: int) -> User | None:
        return self.db.scalar(
            select(User).where(User.id == user_id, User.tenant_id == tenant_id, User.is_deleted.is_(False))
        )

    def get_by_login(self, login: str) -> User | None:
        return self.db.scalar(
            select(User).where(User.login_lower == login.strip().lower(), User.is_deleted.is_(False))
        )

    def login_taken(self, login: str, exclude_id: int | None = None) -> bool:
        user = self.get_by_login(login)
        return user is not None and user.id != exclude_id

    def list_in_tenant(self, tenant_id: int) -> list[User]:
        return list(
            self.db.scalars(
                select(User).where(User.tenant_id == tenant_id, User.is_deleted.is_(False)).order_by(User.id)
            )
        )

    def count_owners(self, tenant_id: int) -> int:
        return self.db.scalar(
            select(func.count()).where(User.tenant_id == tenant_id, User.role == OWNER, User.is_deleted.is_(False))
        )

    def add(self, user: User) -> User:
        self.db.add(user)
        self.db.flush()
        return user
