"""HTTP-адреса «Подтверждение чайханы»: чайхана присылает фото и телефон, администратор программы проверяет."""
from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database import get_db
from app.modules.platform.router import platform_admin
from app.modules.users.models import User
from app.modules.verification import service
from app.modules.verification.service import RejectIn, SendIn, VerificationOut

router = APIRouter(tags=["Подтверждение чайханы"])
NO_CACHE = {"Cache-Control": "private, no-store"}


@router.get("/verification", response_model=VerificationOut)
def mine(actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.mine(db, actor)


@router.post("/verification", response_model=VerificationOut)
def send(data: SendIn, actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.send(db, actor, data)


@router.delete("/verification/photos/{index}", response_model=VerificationOut)
def remove_photo(index: int, actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.remove_photo(db, actor, index)


@router.get("/verification/photos/{index}")
def photo(index: int, actor: User = Depends(get_current_user)):
    path, media = service.photo(actor.tenant, index)
    return FileResponse(path, media_type=media, headers=NO_CACHE)


@router.get("/platform/verification/{tenant_id}", response_model=VerificationOut)
def admin_view(tenant_id: int, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return service.admin_view(db, tenant_id)


@router.get("/platform/verification/{tenant_id}/photos/{index}")
def admin_photo(tenant_id: int, index: int, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    path, media = service.admin_photo(db, tenant_id, index)
    return FileResponse(path, media_type=media, headers=NO_CACHE)


@router.post("/platform/verification/{tenant_id}/approve", response_model=VerificationOut)
def approve(tenant_id: int, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return service.approve(db, actor, tenant_id)


@router.post("/platform/verification/{tenant_id}/reject", response_model=VerificationOut)
def reject(tenant_id: int, data: RejectIn, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return service.reject(db, actor, tenant_id, data)
