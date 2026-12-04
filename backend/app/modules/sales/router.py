"""HTTP-адреса раздела «Продажа»."""
from datetime import date

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.business_dates import today_for
from app.core.danger import confirm_danger
from app.core.dependencies import require_any_permission, require_permission
from app.database import get_db
from app.modules.sales import service
from app.modules.sales.schemas import SaleCreate, SaleCreatedOut, SaleDetailOut, SaleOut
from app.modules.users.models import User

router = APIRouter(prefix="/sales", tags=["Продажа"])
can_view = require_any_permission("sales", "money.view_all")


@router.post("", response_model=SaleCreatedOut, status_code=201)
def create_sale(data: SaleCreate, actor: User = Depends(require_permission("sales")), db: Session = Depends(get_db)):
    return service.create_sale(db, actor, data)


@router.get("", response_model=list[SaleOut])
def list_sales(date_from: date | None = Query(None), date_to: date | None = Query(None),
               actor: User = Depends(can_view), db: Session = Depends(get_db)):
    """Без дат — продажи сегодня."""
    today = today_for(actor)
    return service.list_sales(db, actor, date_from or today, date_to or today)


@router.get("/popular", response_model=list[int])
def popular(actor: User = Depends(require_permission("sales")), db: Session = Depends(get_db)):
    """Блюда по порядку: самые продаваемые за 14 дней — первыми (для «Частые» в кассе)."""
    return service.popular_dishes(db, actor)


@router.get("/{sale_id}", response_model=SaleDetailOut)
def sale_detail(sale_id: int, actor: User = Depends(can_view), db: Session = Depends(get_db)):
    return service.sale_detail(db, actor, sale_id)


@router.delete("/{sale_id}", status_code=204)
def delete_sale(sale_id: int, actor: User = Depends(require_permission("money.delete")),
                _confirmed: User = Depends(confirm_danger), db: Session = Depends(get_db)):
    service.delete_sale(db, actor, sale_id)
    return Response(status_code=204)
