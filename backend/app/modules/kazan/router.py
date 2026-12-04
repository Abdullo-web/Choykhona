"""HTTP-адреса «Казан»: закладывает повар (право «Приход и расход склада»), удаляет — право «Удалять со склада»."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.danger import confirm_danger
from app.core.dependencies import require_any_permission, require_permission
from app.database import get_db
from app.modules.kazan import service
from app.modules.kazan.schemas import DishPrefill, KazanCreatedOut, KazanIn, KazanOut, ModeIn
from app.modules.users.models import User

router = APIRouter(prefix="/kazan", tags=["Казан"])
can_cook = require_permission("stock.move")
can_view = require_any_permission("stock.move", "reports", "stock.prices")


@router.get("/dishes", response_model=list[DishPrefill])
def dishes(actor: User = Depends(can_cook), db: Session = Depends(get_db)):
    return service.dishes(db, actor)


@router.get("", response_model=list[KazanOut])
def list_kazans(days: int = Query(7, ge=1, le=60), actor: User = Depends(can_view), db: Session = Depends(get_db)):
    return service.list_kazans(db, actor, days)


@router.post("", response_model=KazanCreatedOut, status_code=201)
def create(data: KazanIn, actor: User = Depends(can_cook), db: Session = Depends(get_db)):
    """Заложить казан: продукты списываются со склада сейчас, продажи этого блюда их больше не списывают."""
    return service.create_kazan(db, actor, data)


@router.delete("/{kazan_id}", status_code=204)
def delete(kazan_id: int, actor: User = Depends(can_view), _confirmed: User = Depends(confirm_danger), db: Session = Depends(get_db)):
    service.delete_kazan(db, actor, kazan_id)


@router.put("/dishes/{dish_id}/mode", status_code=204)
def set_mode(dish_id: int, data: ModeIn, actor: User = Depends(require_permission("menu")), db: Session = Depends(get_db)):
    service.set_mode(db, actor, dish_id, data)
