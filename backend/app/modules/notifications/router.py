"""HTTP-адреса: чат чайханы с администратором программы и уведомления от него.
В чайхане видят владелец и те, у кого право «Сотрудники»."""
from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, has_permission, require_permission
from app.database import get_db
from app.modules.notifications import reminders, service
from app.modules.notifications.schemas import (
    BroadcastOut, MessageIn, MessageOut, NoticeIn, NoticeRow, ThreadRow, UnreadOut,
)
from app.modules.platform.router import platform_admin
from app.modules.users.models import User

can_read = require_permission("users")
PHOTO_CACHE = {"Cache-Control": "private, max-age=86400"}

router = APIRouter(tags=["Уведомления и чат"])


@router.get("/notifications/unread", response_model=UnreadOut)
def unread(actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Сообщения и уведомления — владельцу и с правом «Сотрудники»; напоминания — каждому по его правам."""
    out = service.unread(db, actor) if has_permission(actor, "users") else UnreadOut(notices=0, chat=0)
    items = reminders.cached(db, actor)
    out.reminders = len(items)
    out.reminders_key = reminders.key(items)
    return out


@router.get("/notifications/reminders", response_model=list[reminders.Reminder])
def my_reminders(actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return reminders.remember(actor, reminders.reminders(db, actor))


@router.get("/notifications", response_model=list[MessageOut])
def notices(actor: User = Depends(can_read), db: Session = Depends(get_db)):
    return service.notices(db, actor)


@router.get("/notifications/{message_id}/photo")
def notice_photo(message_id: int, actor: User = Depends(can_read), db: Session = Depends(get_db)):
    path, media_type = service.my_photo(db, actor, message_id)
    return FileResponse(path, media_type=media_type, headers=PHOTO_CACHE)


@router.get("/chat", response_model=list[MessageOut])
def chat(actor: User = Depends(can_read), db: Session = Depends(get_db)):
    return service.chat(db, actor)


@router.post("/chat", response_model=MessageOut, status_code=201)
def send(data: MessageIn, actor: User = Depends(can_read), db: Session = Depends(get_db)):
    """Написать администратору программы (ошибка, вопрос, фото экрана)."""
    return service.send_to_admin(db, actor, data)


@router.get("/chat/{message_id}/photo")
def photo(message_id: int, actor: User = Depends(can_read), db: Session = Depends(get_db)):
    path, media_type = service.my_photo(db, actor, message_id)
    return FileResponse(path, media_type=media_type, headers=PHOTO_CACHE)


admin = APIRouter(prefix="/platform", tags=["Админка: чат и уведомления"])


@admin.get("/messages", response_model=list[ThreadRow])
def threads(actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return service.threads(db)


@admin.get("/messages/unread", response_model=UnreadOut)
def admin_unread(actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return service.admin_unread(db)


@admin.get("/messages/{tenant_id}", response_model=list[MessageOut])
def tenant_chat(tenant_id: int, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return service.tenant_chat(db, tenant_id)


@admin.post("/messages/{tenant_id}", response_model=MessageOut, status_code=201)
def send_to_tenant(tenant_id: int, data: MessageIn, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return service.send_to_tenant(db, actor, tenant_id, data)


@admin.get("/messages/{tenant_id}/photo/{message_id}")
def tenant_photo(tenant_id: int, message_id: int, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    path, media_type = service.tenant_photo(db, tenant_id, message_id)
    return FileResponse(path, media_type=media_type, headers=PHOTO_CACHE)


@admin.get("/notices", response_model=list[NoticeRow])
def sent_notices(actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return service.sent_notices(db)


@admin.get("/notices/{message_id}/photo")
def admin_notice_photo(message_id: int, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    path, media_type = service.notice_photo(db, message_id)
    return FileResponse(path, media_type=media_type, headers=PHOTO_CACHE)


@admin.post("/notices", response_model=BroadcastOut, status_code=201)
def broadcast(data: NoticeIn, actor: User = Depends(platform_admin), db: Session = Depends(get_db)):
    return service.broadcast(db, actor, data)
