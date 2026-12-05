"""Данные экрана кухни."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class KitchenItemOut(BaseModel):
    name_ru: str
    name_tj: str
    half: bool
    qty: int
    note: str


class TicketOut(BaseModel):
    id: int
    number: int
    label: str
    source: str
    status: str
    note: str
    author_name: str | None
    created_at: datetime
    started_at: datetime | None
    ready_at: datetime | None
    items: list[KitchenItemOut]


class BoardOut(BaseModel):
    now: datetime  # время сервера — таймеры на планшете считаются от него
    tickets: list[TicketOut]  # новые и готовящиеся, самые старые первыми
    ready: list[TicketOut]  # отданные за последние 30 минут (можно вернуть)


class StatusIn(BaseModel):
    status: Literal["new", "cooking", "ready"]
