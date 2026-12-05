"""HTTP-адреса «Кухня»: экран повара (право «Экран кухни»)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import require_permission
from app.database import get_db
from app.modules.kitchen import service
from app.modules.kitchen.schemas import BoardOut, StatusIn, TicketOut
from app.modules.users.models import User

router = APIRouter(prefix="/kitchen", tags=["Кухня"])
can_cook = require_permission("kitchen")


@router.get("", response_model=BoardOut)
def board(actor: User = Depends(can_cook), db: Session = Depends(get_db)):
    """Что готовить сейчас. Планшет спрашивает каждые несколько секунд."""
    return service.board(db, actor)


@router.post("/{ticket_id}/status", response_model=TicketOut)
def set_status(ticket_id: int, data: StatusIn, actor: User = Depends(can_cook), db: Session = Depends(get_db)):
    return service.set_status(db, actor, ticket_id, data.status)
