"""HTTP-адреса раздела «Сотрудники и доступ» (право «users»)."""
from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.danger import confirm_danger
from app.core.dependencies import require_permission
from app.database import get_db
from app.modules.users import service
from app.modules.users.models import User
from app.modules.users.schemas import RolesOut, UserCreate, UserOut, UserUpdate

router = APIRouter(prefix="/users", tags=["Сотрудники"])
can_manage = require_permission("users")


@router.get("/roles", response_model=RolesOut)
def roles(_: User = Depends(can_manage)):
    return service.roles_info()


@router.get("", response_model=list[UserOut])
def list_users(actor: User = Depends(can_manage), db: Session = Depends(get_db)):
    return service.list_users(db, actor)


@router.post("", response_model=UserOut, status_code=201)
def create_user(data: UserCreate, actor: User = Depends(can_manage), db: Session = Depends(get_db)):
    return service.create_user(db, actor, data)


@router.patch("/{user_id}", response_model=UserOut)
def update_user(user_id: int, data: UserUpdate, actor: User = Depends(can_manage), db: Session = Depends(get_db)):
    return service.update_user(db, actor, user_id, data)


@router.delete("/{user_id}", status_code=204)
def delete_user(user_id: int, actor: User = Depends(can_manage), _confirmed: User = Depends(confirm_danger), db: Session = Depends(get_db)):
    service.delete_user(db, actor, user_id)
    return Response(status_code=204)
