"""HTTP-адреса категорий. Список видят все (он нужен в окне «Доход / Расход»), менять — право «categories»."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, has_permission, require_permission
from app.database import get_db
from app.modules.categories import service
from app.modules.categories.schemas import CategoryCreate, CategoryOut, CategoryUpdate
from app.modules.users.models import User

router = APIRouter(prefix="/categories", tags=["Категории"])
can_manage = require_permission("categories")


@router.get("", response_model=list[CategoryOut])
def list_categories(
    include_hidden: bool = Query(False),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Скрытые категории видны только тем, кто управляет категориями.
    show_hidden = include_hidden and has_permission(actor, "categories")
    return service.list_categories(db, actor, show_hidden)


@router.post("", response_model=CategoryOut, status_code=201)
def create_category(data: CategoryCreate, actor: User = Depends(can_manage), db: Session = Depends(get_db)):
    return service.create_category(db, actor, data)


@router.patch("/{category_id}", response_model=CategoryOut)
def update_category(category_id: int, data: CategoryUpdate, actor: User = Depends(can_manage),
                    db: Session = Depends(get_db)):
    return service.update_category(db, actor, category_id, data)
