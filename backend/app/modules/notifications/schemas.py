from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator


class MessageIn(BaseModel):
    text: str = Field(default="", max_length=2000)
    photo: str | None = Field(default=None, max_length=15_000_000)  # data:image/jpeg;base64,...

    @field_validator("text")
    @classmethod
    def _text(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def _not_empty(self):
        if not self.text and not self.photo:
            raise ValueError("empty")
        return self


class NoticeIn(BaseModel):
    """Уведомление (можно как рекламный пост): текст, фото, кнопка-ссылка."""
    text: str = Field(default="", max_length=2000)
    photo: str | None = Field(default=None, max_length=15_000_000)
    link: str = Field(default="", max_length=500)

    @field_validator("text")
    @classmethod
    def _text(cls, value: str) -> str:
        return value.strip()

    @field_validator("link")
    @classmethod
    def _link(cls, value: str) -> str:
        value = value.strip()
        if not value:
            return ""
        if " " in value or "." not in value:
            raise ValueError("link_invalid")
        if not value.lower().startswith(("http://", "https://")):
            value = "https://" + value
        return value

    @model_validator(mode="after")
    def _not_empty(self):
        if not self.text and not self.photo:
            raise ValueError("empty")
        return self


class MessageOut(BaseModel):
    id: int
    from_admin: bool
    text: str
    has_photo: bool
    link: str = ""
    author_name: str
    created_at: datetime
    read: bool


class UnreadOut(BaseModel):
    notices: int  # новые уведомления
    chat: int  # новые сообщения в чате
    reminders: int = 0  # напоминания (товар заканчивается, смена не закрыта…)
    reminders_key: str = ""
    pending_tenants: int = 0  # админке: чайханы ждут проверки  # «отпечаток» напоминаний: сайт прячет цифру, если человек их уже видел


class ThreadRow(BaseModel):
    tenant_id: int
    tenant_name: str
    last_text: str
    last_photo: bool
    last_at: datetime
    last_from_admin: bool
    unread: int  # от чайханы, ещё не прочитано администратором


class NoticeRow(BaseModel):
    id: int  # одно из сообщений рассылки (для фото)
    text: str
    has_photo: bool
    link: str
    created_at: datetime
    sent: int  # скольким чайханам
    read: int  # сколько уже прочитали


class BroadcastOut(BaseModel):
    sent: int
