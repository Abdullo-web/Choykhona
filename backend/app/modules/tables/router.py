"""HTTP-адреса «Столы». Работать со счетами — право «sales», настраивать столы — «menu».
Меню по QR на столе — без входа (/api/public/tables/…)."""
from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.common import live
from app.core.danger import confirm_danger
from app.core.dependencies import require_permission
from app.database import get_db
from app.modules.sales.schemas import SaleCreatedOut
from app.modules.tables import service
from app.modules.tables.schemas import (
    CloseIn, GuestOrderIn, GuestTableOut, ItemsIn, OpenIn, OrderOut, QtyIn, QuickSetupIn, TableIn, TableOut,
)
from app.modules.users.models import User

router = APIRouter(tags=["Столы"])
can_sell = require_permission("sales")
can_setup = require_permission("menu")


@router.get("/tables", response_model=list[TableOut])
def list_tables(include_hidden: bool = Query(False), actor: User = Depends(can_sell), db: Session = Depends(get_db)):
    return service.list_tables(db, actor, include_hidden)


@router.post("/tables", response_model=TableOut, status_code=201)
def create_table(data: TableIn, actor: User = Depends(can_setup), db: Session = Depends(get_db)):
    return service.create_table(db, actor, data)


@router.post("/tables/quick-setup", response_model=list[TableOut], status_code=201)
def quick_setup(data: QuickSetupIn, actor: User = Depends(can_setup), db: Session = Depends(get_db)):
    return service.quick_setup(db, actor, data)


@router.put("/tables/{table_id}", response_model=TableOut)
def update_table(table_id: int, data: TableIn, actor: User = Depends(can_setup), db: Session = Depends(get_db)):
    return service.update_table(db, actor, table_id, data)


@router.delete("/tables/{table_id}", status_code=204)
def delete_table(table_id: int, actor: User = Depends(can_setup), db: Session = Depends(get_db)):
    service.delete_table(db, actor, table_id)


@router.post("/tables/{table_id}/open", response_model=OrderOut)
def open_order(table_id: int, data: OpenIn, actor: User = Depends(can_sell), db: Session = Depends(get_db)):
    return service.open_order(db, actor, table_id, data)


@router.get("/orders/{order_id}", response_model=OrderOut)
def get_order(order_id: int, actor: User = Depends(can_sell), db: Session = Depends(get_db)):
    return service.get_order(db, actor, order_id)


@router.post("/orders/{order_id}/items", response_model=OrderOut)
def add_items(order_id: int, data: ItemsIn, actor: User = Depends(can_sell), db: Session = Depends(get_db)):
    return service.add_items(db, actor, order_id, data)


@router.patch("/orders/{order_id}/items/{item_id}", response_model=OrderOut)
def set_qty(order_id: int, item_id: int, data: QtyIn, actor: User = Depends(can_sell), db: Session = Depends(get_db)):
    return service.set_qty(db, actor, order_id, item_id, data)


@router.post("/orders/{order_id}/accept", response_model=OrderOut)
def accept(order_id: int, actor: User = Depends(can_sell), db: Session = Depends(get_db)):
    return service.accept(db, actor, order_id)


@router.post("/orders/{order_id}/close", response_model=SaleCreatedOut)
def close(order_id: int, data: CloseIn, actor: User = Depends(can_sell), db: Session = Depends(get_db)):
    return service.close(db, actor, order_id, data)


@router.post("/orders/{order_id}/cancel", status_code=204)
def cancel(order_id: int, actor: User = Depends(can_sell), _confirmed: User = Depends(confirm_danger), db: Session = Depends(get_db)):
    service.cancel(db, actor, order_id)
    return Response(status_code=204)


# ---------- Гость за столом (без входа) ----------
public = APIRouter(prefix="/public", tags=["Меню по QR (без входа)"])
GUEST_ORDERS_PER_HOUR = 30


def _limit(request: Request) -> None:
    ip = request.client.host if request.client else "?"
    try:
        r = live.sync_redis()
        key = f"table_order:{ip}"
        count = r.incr(key)
        if count == 1:
            r.expire(key, 3600)
        if count > GUEST_ORDERS_PER_HOUR:
            raise AppError(429, "too_many_orders")
    except AppError:
        raise
    except Exception:  # Redis недоступен — не мешаем гостю
        pass


@public.get("/tables/{token}", response_model=GuestTableOut)
def guest_table(token: str, db: Session = Depends(get_db)):
    return service.guest_table(db, token)


@public.post("/tables/{token}/order", response_model=GuestTableOut, status_code=201)
def guest_order(token: str, data: GuestOrderIn, request: Request, db: Session = Depends(get_db)):
    service.guest_table(db, token)
    _limit(request)
    return service.guest_order(db, token, data)
