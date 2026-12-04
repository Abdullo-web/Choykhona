"""HTTP-адреса раздела «Поставщики и долги» (право «suppliers»)."""
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.danger import confirm_danger
from app.core.dependencies import require_any_permission, require_permission
from app.database import get_db
from app.modules.suppliers import service
from app.modules.suppliers.schemas import (
    PaymentCreate, SupplierCreate, SupplierDetailOut, SupplierName, SupplierOut, SuppliersListOut, SupplierUpdate,
)
from app.modules.users.models import User

router = APIRouter(prefix="/suppliers", tags=["Поставщики"])
can_manage = require_permission("suppliers")


@router.get("", response_model=SuppliersListOut)
def list_suppliers(include_hidden: bool = Query(False), actor: User = Depends(can_manage),
                   db: Session = Depends(get_db)):
    return service.list_suppliers(db, actor, include_hidden)


@router.get("/names", response_model=list[SupplierName])
def names(actor: User = Depends(require_any_permission("stock.move", "suppliers")), db: Session = Depends(get_db)):
    """Только имена — для окна «Приход товара»."""
    return service.names(db, actor)


@router.post("", response_model=SupplierOut, status_code=201)
def create_supplier(data: SupplierCreate, actor: User = Depends(can_manage), db: Session = Depends(get_db)):
    return service.create_supplier(db, actor, data)


@router.get("/{supplier_id}", response_model=SupplierDetailOut)
def detail(supplier_id: int, actor: User = Depends(can_manage), db: Session = Depends(get_db)):
    return service.detail(db, actor, supplier_id)


@router.patch("/{supplier_id}", response_model=SupplierOut)
def update_supplier(supplier_id: int, data: SupplierUpdate, actor: User = Depends(can_manage),
                    db: Session = Depends(get_db)):
    return service.update_supplier(db, actor, supplier_id, data)


@router.post("/{supplier_id}/payments", response_model=SupplierOut, status_code=201)
def pay_debt(supplier_id: int, data: PaymentCreate, actor: User = Depends(can_manage), db: Session = Depends(get_db)):
    return service.pay_debt(db, actor, supplier_id, data)


@router.delete("/payments/{payment_id}", status_code=204)
def delete_payment(payment_id: int, actor: User = Depends(can_manage),
                   _: User = Depends(require_permission("money.delete")), _confirmed: User = Depends(confirm_danger), db: Session = Depends(get_db)):
    service.delete_payment(db, actor, payment_id)
    return Response(status_code=204)
