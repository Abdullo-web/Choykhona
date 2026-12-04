"""HTTP-адреса «Инвентаризация» (право «Приход, расход и списание товара»)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import require_permission
from app.database import get_db
from app.modules.inventory import service
from app.modules.inventory.schemas import InventoryIn, InventoryOut
from app.modules.users.models import User

router = APIRouter(prefix="/stock/inventories", tags=["Инвентаризация"])
can_count = require_permission("stock.move")


@router.post("", response_model=InventoryOut, status_code=201)
def create(data: InventoryIn, actor: User = Depends(can_count), db: Session = Depends(get_db)):
    return service.create(db, actor, data)


@router.get("", response_model=list[InventoryOut])
def list_inventories(actor: User = Depends(can_count), db: Session = Depends(get_db)):
    return service.list_inventories(db, actor)
