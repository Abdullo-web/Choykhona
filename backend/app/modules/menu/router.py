"""HTTP-адреса раздела «Меню и рецепты». Список блюд нужен и продаже (право «sales»), менять — право «menu»."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_any_permission, require_permission
from app.database import get_db
from app.modules.menu import service
from app.modules.menu.schemas import DishIn, DishOut, MenuProduct
from app.modules.users.models import User

router = APIRouter(prefix="/menu", tags=["Меню и рецепты"])
can_manage = require_permission("menu")


@router.get("/dishes", response_model=list[DishOut])
def list_dishes(include_hidden: bool = Query(False), actor: User = Depends(require_any_permission("menu", "sales", "loyalty")),
                db: Session = Depends(get_db)):
    return service.list_dishes(db, actor, include_hidden)


@router.post("/standard", response_model=list[str], status_code=201)
def standard_menu(actor: User = Depends(require_permission("menu")), db: Session = Depends(get_db)):
    """Новая чайхана: одной кнопкой добавить плов, шашлыки, курицу гриль, табака, манту с рецептами и продуктами."""
    from app.cli.commands import standard_menu as add_standard

    return add_standard(db, actor.tenant_id)


@router.get("/dishes/{dish_id}", response_model=DishOut)
def get_dish(dish_id: int, actor: User = Depends(require_any_permission("menu", "sales", "loyalty")),
             db: Session = Depends(get_db)):
    return service.get_dish(db, actor, dish_id)


@router.post("/dishes", response_model=DishOut, status_code=201)
def create_dish(data: DishIn, actor: User = Depends(can_manage), db: Session = Depends(get_db)):
    return service.create_dish(db, actor, data)


@router.put("/dishes/{dish_id}", response_model=DishOut)
def update_dish(dish_id: int, data: DishIn, actor: User = Depends(can_manage), db: Session = Depends(get_db)):
    return service.update_dish(db, actor, dish_id, data)


@router.delete("/dishes/{dish_id}")
def delete_dish(dish_id: int, actor: User = Depends(can_manage), db: Session = Depends(get_db)):
    return {"result": service.delete_dish(db, actor, dish_id)}


@router.get("/products", response_model=list[MenuProduct])
def menu_products(actor: User = Depends(can_manage), db: Session = Depends(get_db)):
    """Продукты со склада для рецепта."""
    return service.menu_products(db, actor)
