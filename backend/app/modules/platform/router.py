"""HTTP-адреса админки хозяина программы (только is_platform_admin, команда make-admin)
и регистрации новой чайханы на сайте (без входа)."""
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.common import live
from app.common.errors import AppError
from app.core.dependencies import get_current_user
from app.core.security import create_token, set_session_cookie
from app.database import get_db
from app.modules.auth.schemas import MeOut
from app.modules.auth.service import me as me_out
from app.modules.platform import service
from app.modules.platform.schemas import (
    DeleteIn, ExtendIn, OverviewOut, PaymentIn, PaymentOut, PublicInfo, ResetPasswordIn, SettingsIO, SignupIn, StaffRow,
    StaffUpdate, TenantCreate, TenantRow, TenantUpdate,
)
from app.modules.users.models import User

router = APIRouter(prefix="/platform", tags=["Админка хозяина программы"])


def platform_admin(user: User = Depends(get_current_user)) -> User:
    if not user.is_platform_admin:
        raise AppError(403, "forbidden")
    return user


@router.get("/overview", response_model=OverviewOut)
def overview(actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return service.overview(db, actor)


@router.get("/tenants", response_model=list[TenantRow])
def list_tenants(actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return service.list_tenants(db, actor)


@router.post("/tenants", response_model=TenantRow, status_code=201)
def create_tenant(data: TenantCreate, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return service.create_tenant(db, actor, data)


@router.patch("/tenants/{tenant_id}", response_model=TenantRow)
def update_tenant(tenant_id: int, data: TenantUpdate, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return service.update_tenant(db, actor, tenant_id, data)


@router.post("/tenants/{tenant_id}/extend", response_model=TenantRow)
def extend(tenant_id: int, data: ExtendIn, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return service.extend(db, actor, tenant_id, data)


@router.post("/tenants/{tenant_id}/payments", response_model=TenantRow, status_code=201)
def add_payment(tenant_id: int, data: PaymentIn, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return service.add_payment(db, actor, tenant_id, data)


@router.post("/tenants/{tenant_id}/reset-password", status_code=204)
def reset_password(tenant_id: int, data: ResetPasswordIn, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    service.reset_owner_password(db, actor, tenant_id, data)
    return Response(status_code=204)


@router.post("/tenants/{tenant_id}/support-login", response_model=MeOut)
def support_login(tenant_id: int, response: Response, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    """«Войти в чайхану для помощи»: открывается программа глазами владельца на 2 часа; запись в журнале чайханы."""
    owner = service.support_login(db, actor, tenant_id)
    set_session_cookie(response, create_token(owner.id, owner.tenant_id, owner.token_version, support_by=actor.id))
    out = me_out(owner)
    out.support_by = actor.name
    return out


@router.get("/tenants/{tenant_id}/staff", response_model=list[StaffRow])
def staff(tenant_id: int, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return service.staff(db, actor, tenant_id)


@router.patch("/tenants/{tenant_id}/staff/{user_id}", response_model=list[StaffRow])
def update_staff(tenant_id: int, user_id: int, data: StaffUpdate, actor: User = Depends(platform_admin),
                 db: Session = Depends(get_db)):
    return service.update_staff(db, actor, tenant_id, user_id, data)


@router.post("/tenants/{tenant_id}/delete", status_code=204)
def delete_tenant(tenant_id: int, data: DeleteIn, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    service.delete_tenant(db, actor, tenant_id, data)
    return Response(status_code=204)


@router.get("/payments", response_model=list[PaymentOut])
def list_payments(tenant_id: int | None = None, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return service.list_payments(db, actor, tenant_id)


@router.delete("/payments/{payment_id}", status_code=204)
def delete_payment(payment_id: int, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    service.delete_payment(db, actor, payment_id)
    return Response(status_code=204)


@router.get("/settings", response_model=SettingsIO)
def read_settings(actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    result = service.read_settings(db)
    db.commit()
    return result


@router.put("/settings", response_model=SettingsIO)
def update_settings(data: SettingsIO, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return service.update_settings(db, actor, data)


# ---------- Сайт (без входа) ----------
public = APIRouter(prefix="/public", tags=["Сайт: регистрация"])
SIGNUPS_PER_HOUR = 5


def _limit(request: Request) -> None:
    ip = request.client.host if request.client else "?"
    try:
        r = live.sync_redis()
        key = f"signup:{ip}"
        count = r.incr(key)
        if count == 1:
            r.expire(key, 3600)
        if count > SIGNUPS_PER_HOUR:
            raise AppError(429, "too_many_signups")
    except AppError:
        raise
    except Exception:  # Redis недоступен — не мешаем
        pass


@public.get("/info", response_model=PublicInfo)
def public_info(db: Session = Depends(get_db)):
    """Цена, пробный срок и контакты — для сайта."""
    return service.public_info(db)


@public.post("/signup", response_model=MeOut, status_code=201)
def signup(data: SignupIn, request: Request, response: Response, db: Session = Depends(get_db)):
    """Новая чайхана регистрируется сама и сразу входит в программу."""
    _limit(request)
    owner = service.signup(db, request, data)
    set_session_cookie(response, create_token(owner.id, owner.tenant_id, owner.token_version))
    return me_out(owner)

