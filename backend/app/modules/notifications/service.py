"""Чат чайханы с администратором программы (с фото) и уведомления от администратора."""
from pathlib import Path

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.common.uploads import MEDIA_TYPES, photo_path, save_photo
from app.modules.notifications.models import Message
from app.modules.notifications.schemas import (
    BroadcastOut, MessageIn, MessageOut, NoticeIn, NoticeRow, ThreadRow, UnreadOut,
)
from app.modules.tenants.models import Tenant
from app.modules.users.models import User

CHAT, NOTICE = "chat", "notice"
ADMIN_NAME = "Администратор программы"


def _out(m: Message) -> MessageOut:
    name = ADMIN_NAME if m.from_admin else (m.author.name if m.author else "")
    return MessageOut(id=m.id, from_admin=m.from_admin, text=m.text, has_photo=bool(m.photo), link=m.link or "", author_name=name,
                      created_at=m.created_at, read=m.read_at is not None)


def _list(db: Session, tenant_id: int, kind: str) -> list[Message]:
    """Последние 300 — по порядку, старые сверху (как в мессенджере)."""
    rows = list(db.scalars(select(Message).where(Message.tenant_id == tenant_id, Message.kind == kind)
                           .order_by(Message.id.desc()).limit(300)))
    return rows[::-1]


def _mark_read(db: Session, tenant_id: int, kind: str, from_admin: bool) -> None:
    db.execute(update(Message).where(Message.tenant_id == tenant_id, Message.kind == kind,
                                     Message.from_admin.is_(from_admin), Message.read_at.is_(None))
               .values(read_at=func.now()))


def _count_unread(db: Session, *where) -> int:
    return db.scalar(select(func.count()).select_from(Message).where(Message.read_at.is_(None), *where)) or 0


def _add(db: Session, tenant_id: int, from_admin: bool, actor: User, data: MessageIn) -> MessageOut:
    photo = save_photo(tenant_id, data.photo) if data.photo else None
    m = Message(tenant_id=tenant_id, kind=CHAT, from_admin=from_admin, text=data.text, photo=photo, author_id=actor.id)
    db.add(m)
    db.commit()
    db.refresh(m)
    return _out(m)


def _photo(db: Session, tenant_id: int, message_id: int) -> tuple[Path, str]:
    m = db.get(Message, message_id)
    if not m or m.tenant_id != tenant_id or not m.photo:
        raise AppError(404, "not_found")
    path = photo_path(m.photo)
    if not path.exists():
        raise AppError(404, "not_found")
    return path, MEDIA_TYPES.get(path.suffix, "application/octet-stream")


# ---------- Чайхана ----------

def unread(db: Session, actor: User) -> UnreadOut:
    mine = (Message.tenant_id == actor.tenant_id, Message.from_admin.is_(True))
    return UnreadOut(notices=_count_unread(db, *mine, Message.kind == NOTICE),
                     chat=_count_unread(db, *mine, Message.kind == CHAT))


def notices(db: Session, actor: User) -> list[MessageOut]:
    rows = _list(db, actor.tenant_id, NOTICE)[::-1]  # уведомления — новые сверху
    _mark_read(db, actor.tenant_id, NOTICE, from_admin=True)
    db.commit()
    return [_out(m) for m in rows]


def chat(db: Session, actor: User) -> list[MessageOut]:
    rows = _list(db, actor.tenant_id, CHAT)
    _mark_read(db, actor.tenant_id, CHAT, from_admin=True)
    db.commit()
    return [_out(m) for m in rows]


def send_to_admin(db: Session, actor: User, data: MessageIn) -> MessageOut:
    return _add(db, actor.tenant_id, False, actor, data)


def my_photo(db: Session, actor: User, message_id: int) -> tuple[Path, str]:
    return _photo(db, actor.tenant_id, message_id)


# ---------- Администратор программы ----------

def threads(db: Session) -> list[ThreadRow]:
    last_id = (select(Message.tenant_id, func.max(Message.id).label("mid"))
               .where(Message.kind == CHAT).group_by(Message.tenant_id).subquery())
    unread_q = (select(Message.tenant_id, func.count().label("n"))
                .where(Message.kind == CHAT, Message.from_admin.is_(False), Message.read_at.is_(None))
                .group_by(Message.tenant_id).subquery())
    rows = db.execute(
        select(Message, Tenant.name, func.coalesce(unread_q.c.n, 0))
        .join(last_id, Message.id == last_id.c.mid)
        .join(Tenant, Tenant.id == Message.tenant_id)
        .outerjoin(unread_q, unread_q.c.tenant_id == Message.tenant_id)
        .order_by(Message.id.desc())
    ).all()
    return [ThreadRow(tenant_id=m.tenant_id, tenant_name=name, last_text=m.text, last_photo=bool(m.photo),
                      last_at=m.created_at, last_from_admin=m.from_admin, unread=n) for m, name, n in rows]


def admin_unread(db: Session) -> UnreadOut:
    from app.modules.verification.service import pending_count

    return UnreadOut(notices=0, chat=_count_unread(db, Message.kind == CHAT, Message.from_admin.is_(False)),
                     pending_tenants=pending_count(db))


def _tenant(db: Session, tenant_id: int) -> Tenant:
    tenant = db.get(Tenant, tenant_id)
    if not tenant:
        raise AppError(404, "not_found")
    return tenant


def tenant_chat(db: Session, tenant_id: int) -> list[MessageOut]:
    _tenant(db, tenant_id)
    rows = _list(db, tenant_id, CHAT)
    _mark_read(db, tenant_id, CHAT, from_admin=False)
    db.commit()
    return [_out(m) for m in rows]


def send_to_tenant(db: Session, actor: User, tenant_id: int, data: MessageIn) -> MessageOut:
    _tenant(db, tenant_id)
    return _add(db, tenant_id, True, actor, data)


def tenant_photo(db: Session, tenant_id: int, message_id: int) -> tuple[Path, str]:
    return _photo(db, tenant_id, message_id)


def broadcast(db: Session, actor: User, data: NoticeIn) -> BroadcastOut:
    """Уведомление всем работающим чайханам (кроме своей служебной)."""
    ids = list(db.scalars(select(Tenant.id).where(Tenant.is_active.is_(True), Tenant.id != actor.tenant_id)))
    photo = save_photo(actor.tenant_id, data.photo) if data.photo else None  # один файл на всю рассылку
    for tid in ids:
        db.add(Message(tenant_id=tid, kind=NOTICE, from_admin=True, text=data.text, photo=photo, link=data.link,
                       author_id=actor.id))
    db.commit()
    return BroadcastOut(sent=len(ids))


def sent_notices(db: Session) -> list[NoticeRow]:
    """Отправленные уведомления: одно объявление всем = одна строка."""
    rows = db.execute(
        select(func.min(Message.id), Message.text, Message.photo, Message.link, func.min(Message.created_at),
               func.count(), func.count(Message.read_at))
        .where(Message.kind == NOTICE)
        .group_by(Message.text, Message.photo, Message.link, func.date_trunc("minute", Message.created_at))
        .order_by(func.min(Message.created_at).desc()).limit(50)
    ).all()
    return [NoticeRow(id=mid, text=text, has_photo=bool(photo), link=link or "", created_at=at, sent=n, read=r)
            for mid, text, photo, link, at, n, r in rows]


def notice_photo(db: Session, message_id: int) -> tuple[Path, str]:
    m = db.get(Message, message_id)
    if not m or m.kind != NOTICE:
        raise AppError(404, "not_found")
    return _photo(db, m.tenant_id, message_id)
