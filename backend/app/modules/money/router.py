"""HTTP-адреса раздела «Деньги»."""
from datetime import date

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.danger import confirm_danger
from app.core.dependencies import require_any_permission, require_permission
from app.database import get_db
from app.modules.money import service
from app.modules.money.schemas import Balance, MoneyListOut, MoneyType, TransactionCreate, TransactionOut
from app.modules.users.models import User

router = APIRouter(prefix="/money", tags=["Деньги"])


@router.get("", response_model=MoneyListOut)
def list_money(
    date_from: date = Query(...),
    date_to: date = Query(...),
    type: MoneyType | None = Query(None),
    actor: User = Depends(require_any_permission("money.create", "money.view_all")),
    db: Session = Depends(get_db),
):
    return service.list_money(db, actor, date_from, date_to, type)


@router.post("", response_model=TransactionOut, status_code=201)
def create_transaction(data: TransactionCreate, actor: User = Depends(require_permission("money.create")),
                       db: Session = Depends(get_db)):
    return service.create_transaction(db, actor, data)


@router.delete("/{transaction_id}", status_code=204)
def delete_transaction(transaction_id: int, actor: User = Depends(require_permission("money.delete")),
                       _confirmed: User = Depends(confirm_danger), db: Session = Depends(get_db)):
    service.delete_transaction(db, actor, transaction_id)
    return Response(status_code=204)


@router.get("/balances", response_model=list[Balance])
def balances(actor: User = Depends(require_permission("reports")), db: Session = Depends(get_db)):
    return service.balances(db, actor)
