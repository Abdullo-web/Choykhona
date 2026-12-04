"""Уведомления: переписка чайханы с администратором программы.
Чайхана пишет об ошибке или вопросе, администратор отвечает или шлёт объявление всем."""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, CreatedAtMixin
from app.modules.users.models import User


class Message(CreatedAtMixin, Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    from_admin: Mapped[bool] = mapped_column(default=False)  # True — от администратора программы
    kind: Mapped[str] = mapped_column(String(10), default="chat", server_default="chat")  # chat — переписка, notice — уведомление
    text: Mapped[str] = mapped_column(String(2000), default="")
    photo: Mapped[str | None] = mapped_column(String(200))  # путь внутри data/uploads
    link: Mapped[str] = mapped_column(String(500), default="", server_default="")  # кнопка-ссылка в уведомлении
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # прочитал получатель

    author: Mapped[User | None] = relationship(lazy="joined")
