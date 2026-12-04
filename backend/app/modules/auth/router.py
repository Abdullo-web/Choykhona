"""HTTP-адреса входа. Вход хранится в безопасном cookie (JWT), недоступном скриптам."""
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.core.dependencies import get_current_user
from app.config import settings
from app.core.security import clear_session_cookie, create_token, decode_token, set_session_cookie
from app.database import get_db
from app.modules.auth import service
from app.modules.auth.schemas import ChangePasswordIn, LoginIn, LoginRow, MeOut, OwnerPinIn, SetupIn, SetupStatusOut
from app.modules.users.models import User

router = APIRouter(prefix="/auth", tags=["Вход"])


def _start_session(response: Response, user: User) -> None:
    set_session_cookie(response, create_token(user.id, user.tenant_id, user.token_version))


@router.get("/setup-status", response_model=SetupStatusOut)
def setup_status(db: Session = Depends(get_db)):
    return SetupStatusOut(needs_setup=service.needs_setup(db))


@router.post("/setup", response_model=MeOut, status_code=201)
def setup(data: SetupIn, request: Request, response: Response, db: Session = Depends(get_db)):
    user = service.setup(db, request, data)
    _start_session(response, user)
    return service.me(user)


@router.post("/login", response_model=MeOut)
def login(data: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    user = service.login(db, request, data)
    _start_session(response, user)
    return service.me(user)


@router.post("/logout", status_code=204)
def logout(request: Request, db: Session = Depends(get_db)):
    """Выход работает всегда — даже если вход уже недействителен (например, кончилась смена)."""
    try:
        service.logout(db, request, get_current_user(request, db))
    except AppError:
        pass
    response = Response(status_code=204)
    clear_session_cookie(response)
    return response


def _support_admin(request: Request, db: Session) -> User | None:
    """Если это вход «для помощи» — кто из администраторов программы вошёл."""
    payload = decode_token(request.cookies.get(settings.cookie_name, "")) or {}
    admin = db.get(User, payload["sup"]) if payload.get("sup") else None
    return admin if admin and admin.is_platform_admin and admin.is_active and not admin.is_deleted else None


@router.get("/me", response_model=MeOut)
def me(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    out = service.me(user)
    admin = _support_admin(request, db)
    out.support_by = admin.name if admin else None
    return out


@router.post("/support-exit", response_model=MeOut)
def support_exit(request: Request, response: Response, db: Session = Depends(get_db)):
    """Выйти из режима помощи — обратно в админку."""
    admin = _support_admin(request, db)
    if not admin:
        raise AppError(403, "forbidden")
    _start_session(response, admin)
    return service.me(admin)


@router.post("/change-password", status_code=204)
def change_password(data: ChangePasswordIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user = service.change_password(db, user, data)
    response = Response(status_code=204)
    _start_session(response, user)
    return response


@router.put("/owner-pin", status_code=204)
def owner_pin(data: OwnerPinIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """PIN владельца: без него нельзя удалить чек, запись денег, движение склада и т. п."""
    service.set_owner_pin(db, user, data)


@router.get("/my-logins", response_model=list[LoginRow])
def my_logins(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.my_logins(db, user)


@router.post("/logout-all", status_code=204)
def logout_all(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """«Выйти со всех устройств»: остальные телефоны выкинет сразу, этот остаётся."""
    user = service.logout_everywhere(db, user)
    response = Response(status_code=204)
    _start_session(response, user)
    return response
