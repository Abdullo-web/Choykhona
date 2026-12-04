"""Подтверждение новой чайханы: фото (до 6), телефон, WhatsApp → администратор проверяет → подтвердить / отклонить.
Подтвердили — начинаются пробные месяцы (из настроек админки) и открывается вся программа."""
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.common.time import now_in
from app.common.uploads import MEDIA_TYPES, delete_photo, photo_path, save_photo
from app.core.permissions import OWNER
from app.modules.journal.actions import log_action
from app.modules.notifications.models import Message
from app.modules.tenants.models import Tenant
from app.modules.users.models import User

MAX_PHOTOS = 6
APPROVED, PENDING, REJECTED, DRAFT = "approved", "pending", "rejected", "draft"


class SendIn(BaseModel):
    photos: list[str] = Field(default_factory=list, max_length=MAX_PHOTOS)  # новые фото (data:image/jpeg;base64,…)
    phone: str = Field(min_length=7, max_length=30)
    whatsapp: str = Field(default="", max_length=30)
    comment: str = Field(default="", max_length=300)


class RejectIn(BaseModel):
    note: str = Field(min_length=3, max_length=300)


class VerificationOut(BaseModel):
    status: str
    note: str  # причина отказа
    comment: str
    photos: int  # сколько фото (открываются по номеру)
    phone: str
    whatsapp: str
    sent_at: datetime | None
    name: str = ""
    city: str = ""
    address: str = ""


def _out(t: Tenant) -> VerificationOut:
    return VerificationOut(status=t.verify_status, note=t.verify_note, comment=t.verify_comment, photos=len(t.verify_photos or []),
                           phone=t.phone, whatsapp=t.whatsapp, sent_at=t.verify_sent_at, name=t.name, city=t.city,
                           address=t.address)


def mine(db: Session, actor: User) -> VerificationOut:
    return _out(actor.tenant)


def send(db: Session, actor: User, data: SendIn) -> VerificationOut:
    if actor.role != OWNER:
        raise AppError(403, "forbidden")
    t = actor.tenant
    if t.verify_status == APPROVED:
        raise AppError(409, "already_approved")
    photos = list(t.verify_photos or [])
    if len(photos) + len(data.photos) > MAX_PHOTOS:
        raise AppError(422, "too_many_photos")
    photos += [save_photo(t.id, p) for p in data.photos]
    if not photos:
        raise AppError(422, "photos_required")
    t.verify_photos = photos
    t.phone, t.whatsapp, t.verify_comment = data.phone.strip(), (data.whatsapp or data.phone).strip(), data.comment.strip()
    t.verify_status, t.verify_note, t.verify_sent_at = PENDING, "", datetime.now(timezone.utc)
    log_action(db, actor, "verify_send", {"photos": len(photos)})
    db.commit()
    return _out(t)


def remove_photo(db: Session, actor: User, index: int) -> VerificationOut:
    t = actor.tenant
    if actor.role != OWNER or t.verify_status in (APPROVED, PENDING):
        raise AppError(409, "verification_locked")
    photos = list(t.verify_photos or [])
    if not 0 <= index < len(photos):
        raise AppError(404, "not_found")
    delete_photo(photos.pop(index))
    t.verify_photos = photos
    db.commit()
    return _out(t)


def photo(t: Tenant, index: int) -> tuple[Path, str]:
    photos = t.verify_photos or []
    if not 0 <= index < len(photos):
        raise AppError(404, "not_found")
    path = photo_path(photos[index])
    if not path.exists():
        raise AppError(404, "not_found")
    return path, MEDIA_TYPES.get(path.suffix, "application/octet-stream")


# ---------- Администратор программы ----------

def _tenant(db: Session, tenant_id: int) -> Tenant:
    t = db.get(Tenant, tenant_id)
    if not t:
        raise AppError(404, "not_found")
    return t


def _notify(db: Session, actor: User, t: Tenant, text: str) -> None:
    db.add(Message(tenant_id=t.id, kind="notice", from_admin=True, text=text, author_id=actor.id))


def approve(db: Session, actor: User, tenant_id: int) -> VerificationOut:
    from app.modules.platform.service import add_months, get_settings

    t = _tenant(db, tenant_id)
    months = get_settings(db).trial_months
    t.verify_status, t.verify_note = APPROVED, ""
    if t.paid_until is None and months:
        t.paid_until = add_months(now_in(t.timezone).date(), months)  # бесплатные месяцы — с дня подтверждения
    _notify(db, actor, t, f"✅ Ваша чайхана подтверждена! Программа открыта полностью"
                          + (f", бесплатно до {t.paid_until:%d.%m.%Y}." if t.paid_until else "."))
    log_action(db, actor, "tenant_verify", {"name": t.name, "ok": True})
    db.commit()
    return _out(t)


def reject(db: Session, actor: User, tenant_id: int, data: RejectIn) -> VerificationOut:
    t = _tenant(db, tenant_id)
    t.verify_status, t.verify_note = REJECTED, data.note.strip()
    _notify(db, actor, t, f"Проверка не пройдена: {t.verify_note}. Исправьте и отправьте заново.")
    log_action(db, actor, "tenant_verify", {"name": t.name, "ok": False, "note": t.verify_note})
    db.commit()
    return _out(t)


def admin_view(db: Session, tenant_id: int) -> VerificationOut:
    return _out(_tenant(db, tenant_id))


def admin_photo(db: Session, tenant_id: int, index: int):
    return photo(_tenant(db, tenant_id), index)


def pending_count(db: Session) -> int:
    from sqlalchemy import func, select

    return db.scalar(select(func.count()).select_from(Tenant).where(Tenant.verify_status == PENDING)) or 0
