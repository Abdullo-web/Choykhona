"""HTTP-адреса раздела «Склад»."""
from datetime import date

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.danger import confirm_danger
from app.core.dependencies import require_any_permission, require_permission
from app.database import get_db
from app.modules.stock import service
from app.modules.stock.schemas import (
    AnyMoveType, MoveCreate, MoveOut, MovesOut, ProductCreate, ProductDetailOut, ProductOut, ProductUpdate, StockOverviewOut,
)
from app.modules.users.models import User

router = APIRouter(prefix="/stock", tags=["Склад"])
# Раздел виден, если есть хоть одно складское право.
can_view = require_any_permission(
    "stock.move", "stock.prices", "stock.delete", "products.create", "products.edit", "products.delete"
)


@router.get("/products", response_model=StockOverviewOut)
def overview(include_hidden: bool = Query(False), actor: User = Depends(can_view), db: Session = Depends(get_db)):
    return service.overview(db, actor, include_hidden)


@router.get("/products/{product_id}", response_model=ProductDetailOut)
def product_detail(product_id: int, actor: User = Depends(can_view), db: Session = Depends(get_db)):
    return service.product_detail(db, actor, product_id)


@router.post("/products", response_model=ProductOut, status_code=201)
def create_product(data: ProductCreate, actor: User = Depends(require_permission("products.create")),
                   db: Session = Depends(get_db)):
    return service.create_product(db, actor, data)


@router.patch("/products/{product_id}", response_model=ProductOut)
def update_product(product_id: int, data: ProductUpdate, actor: User = Depends(require_permission("products.edit")),
                   db: Session = Depends(get_db)):
    return service.update_product(db, actor, product_id, data)


@router.delete("/products/{product_id}")
def delete_product(product_id: int, actor: User = Depends(require_permission("products.delete")),
                   db: Session = Depends(get_db)):
    return {"result": service.delete_product(db, actor, product_id)}


@router.get("/moves", response_model=MovesOut)
def list_moves(
    date_from: date = Query(...),
    date_to: date = Query(...),
    type: AnyMoveType | None = Query(None),
    actor: User = Depends(can_view),
    db: Session = Depends(get_db),
):
    return service.list_moves(db, actor, date_from, date_to, type)


@router.post("/moves", response_model=MoveOut, status_code=201)
def create_move(data: MoveCreate, actor: User = Depends(require_permission("stock.move")),
                db: Session = Depends(get_db)):
    return service.create_move(db, actor, data)


@router.delete("/moves/{move_id}", status_code=204)
def delete_move(move_id: int, actor: User = Depends(require_permission("stock.delete")),
                _confirmed: User = Depends(confirm_danger), db: Session = Depends(get_db)):
    service.delete_move(db, actor, move_id)
    return Response(status_code=204)


@router.get("/moves/{move_id}/photo")
def move_photo(move_id: int, actor: User = Depends(can_view), db: Session = Depends(get_db)):
    path, media_type = service.move_photo(db, actor, move_id)
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "private, max-age=86400"})
