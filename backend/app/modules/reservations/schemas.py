from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Method = Literal["cash", "alif", "dc", "km", "other"]
Status = Literal["booked", "seated", "cancelled", "no_show"]


class ReservationIn(BaseModel):
    table_id: int | None = None
    name: str = Field(min_length=1, max_length=80)
    phone: str = Field(default="", max_length=30)
    guests: int | None = Field(default=None, ge=1, le=500)
    starts_at: datetime  # с часовым поясом (сайт присылает время чайханы)
    minutes: int = Field(default=120, ge=15, le=1440)
    prepay: int = Field(default=0, ge=0, le=10**10)
    prepay_method: Method = "cash"
    comment: str = Field(default="", max_length=200)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("name_required")
        return v


class StatusIn(BaseModel):
    status: Status
    refund: bool = False  # при отмене: вернуть предоплату (запишется расходом)
    refund_method: Method = "cash"


class ReservationOut(BaseModel):
    id: int
    table_id: int | None
    table_name: str | None
    name: str
    phone: str
    guests: int | None
    starts_at: datetime
    minutes: int
    prepay: int
    comment: str
    status: Status
    author_name: str


class NextReservation(BaseModel):
    id: int
    name: str
    guests: int | None
    starts_at: datetime


class TableStat(BaseModel):
    table_id: int
    table_name: str
    orders: int  # сколько счетов закрыли
    avg_minutes: int  # в среднем сидели
    total_minutes: int
    revenue: int


class StatsOut(BaseModel):
    days: int
    tables: list[TableStat]
    avg_minutes: int
    orders: int

