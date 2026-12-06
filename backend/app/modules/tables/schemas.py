"""Проверка данных столов и счетов."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.sales.schemas import Kind, LineIn, Method

TableKind = Literal["table", "topchan", "room"]


class TableIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    kind: TableKind = "table"
    seats: int | None = Field(default=None, ge=1, le=100)
    is_active: bool = True


class QuickSetupIn(BaseModel):
    tables: int = Field(default=10, ge=0, le=60)
    topchans: int = Field(default=4, ge=0, le=30)


class ItemOut(BaseModel):
    id: int
    dish_id: int
    name_ru: str
    name_tj: str
    half: bool
    qty: int
    unit_price: int
    source: str
    status: str
    note: str
    created_at: datetime


class OrderOut(BaseModel):
    id: int
    table_id: int
    table_name: str
    status: str
    guests_count: int | None
    created_at: datetime
    opened_by_name: str | None
    items: list[ItemOut]
    total: int  # принятые блюда
    pending: int  # блюд гостя ждут подтверждения


class TableOut(BaseModel):
    id: int
    name: str
    kind: TableKind
    seats: int | None
    is_active: bool
    qr_token: str | None  # только тем, кто настраивает столы
    order: OrderOut | None  # открытый счёт
    next_reservation: dict | None = None  # ближайшая бронь: {id, name, guests, starts_at}


class OpenIn(BaseModel):
    guests_count: int | None = Field(default=None, ge=1, le=500)


class ItemsIn(BaseModel):
    lines: list[LineIn] = Field(min_length=1, max_length=100)


class QtyIn(BaseModel):
    qty: int = Field(ge=0, le=500)  # 0 — убрать из счёта


class CloseIn(BaseModel):
    kind: Kind = "paid"
    method: Method | None = None
    guest_id: int | None = None
    card_id: int | None = None
    comment: str = Field(default="", max_length=150)
    received: int | None = Field(default=None, ge=0)  # взяли меньше, чем по меню (скидка)
    discount_reason: str = Field(default="", max_length=80)


# ---------- Для гостя (меню по QR, без входа) ----------

class GuestLine(BaseModel):
    dish_id: int
    half: bool = False
    qty: int = Field(ge=1, le=20)


class GuestOrderIn(BaseModel):
    lines: list[GuestLine] = Field(min_length=1, max_length=30)
    note: str = Field(default="", max_length=120)


class MenuDish(BaseModel):
    id: int
    name_ru: str
    name_tj: str
    section: str
    price: int
    half_price: int | None


class GuestItem(BaseModel):
    name_ru: str
    name_tj: str
    half: bool
    qty: int
    unit_price: int
    status: str


class GuestTableOut(BaseModel):
    tenant_name: str
    table_name: str
    menu: list[MenuDish]
    items: list[GuestItem]  # что уже заказано за этим столом
    total: int
