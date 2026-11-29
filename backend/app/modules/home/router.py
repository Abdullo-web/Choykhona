"""HTTP-адрес Главной — одним запросом всё, что разрешено сотруднику."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database import get_db
from app.modules.home import service
from app.modules.home.schemas import HomeOut
from app.modules.users.models import User

router = APIRouter(prefix="/home", tags=["Главная"])


@router.get("", response_model=HomeOut)
def home(actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.home(db, actor)
