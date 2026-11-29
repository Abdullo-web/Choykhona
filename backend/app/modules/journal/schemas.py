"""Формат данных журнала входов для сайта."""
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class LoginLogOut(BaseModel):
    id: int
    user_id: int | None
    user_name: str | None
    login: str
    result: str
    ip: str
    device: str
    created_at: datetime


class ActionOut(BaseModel):
    id: int
    kind: str
    is_change: bool
    data: dict[str, Any]
    user_name: str
    ip: str
    created_at: datetime
