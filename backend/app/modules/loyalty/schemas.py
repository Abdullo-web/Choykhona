"""Проверка данных карт гостей."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Theme = Literal["cobalt", "saffron", "pomegranate", "emerald", "night"]


class ProgramIn(BaseModel):
    name_ru: str = Field(min_length=1, max_length=60)
    name_tj: str = Field(default="", max_length=60)  # пусто — как по-русски
    stamps_needed: int = Field(ge=2, le=30)
    reward_ru: str = Field(min_length=1, max_length=80)
    reward_tj: str = Field(default="", max_length=80)
    reward_dish_id: int | None = None
    theme: Theme = "cobalt"
    dish_ids: list[int] = Field(min_length=1, max_length=200)
    is_active: bool = True

    @model_validator(mode="after")
    def _clean(self):
        self.name_ru = self.name_ru.strip()
        self.reward_ru = self.reward_ru.strip()
        if not self.name_ru or not self.reward_ru:
            raise ValueError("name_required")
        self.name_tj = self.name_tj.strip() or self.name_ru
        self.reward_tj = self.reward_tj.strip() or self.reward_ru
        self.dish_ids = list(dict.fromkeys(self.dish_ids))
        return self


class DishShort(BaseModel):
    id: int
    name_ru: str
    name_tj: str


class ProgramOut(BaseModel):
    id: int
    name_ru: str
    name_tj: str
    stamps_needed: int
    reward_ru: str
    reward_tj: str
    reward_dish: DishShort | None
    theme: Theme
    join_token: str | None  # только тем, кто управляет картами
    is_active: bool
    dishes: list[DishShort]
    cards: int  # сколько гостей с картой
    rewards_given: int


class CardIn(BaseModel):
    program_id: int
    name: str = Field(min_length=1, max_length=60)
    phone: str = Field(default="", max_length=30)

    @field_validator("name", "phone")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()


class CardUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    phone: str | None = Field(default=None, max_length=30)
    is_active: bool | None = None


class StampIn(BaseModel):
    count: int = Field(ge=-30, le=30)  # + поставить, − убрать (целые штампы)

    @field_validator("count")
    @classmethod
    def _not_zero(cls, value: int) -> int:
        if value == 0:
            raise ValueError("count_zero")
        return value


class CardOut(BaseModel):
    id: int
    program_id: int
    program_name_ru: str
    program_name_tj: str
    theme: Theme
    token: str
    code: str
    name: str
    phone: str
    stamps: float  # может быть с половинкой: 3.5
    stamps_needed: int
    rewards_ready: int  # сколько подарков можно выдать сейчас
    total_stamps: float
    rewards: int
    last_visit_at: datetime | None
    created_at: datetime
    is_active: bool


class EventOut(BaseModel):
    kind: str
    stamps: float
    created_at: datetime
    author_name: str | None
    amount: int | None


class CardDetailOut(CardOut):
    events: list[EventOut]


class SaleStamps(BaseModel):
    """Что произошло с картой гостя при продаже — сайт показывает «+2 штампа»."""

    card_id: int
    name: str
    added: float
    stamps: float
    stamps_needed: int
    rewards_ready: int


# ---------- Для гостя (без входа) ----------

class PublicProgram(BaseModel):
    name_ru: str
    name_tj: str
    stamps_needed: int
    reward_ru: str
    reward_tj: str
    theme: Theme
    dishes: list[DishShort]


class PublicCardOut(BaseModel):
    tenant_name: str
    program: PublicProgram
    name: str
    code: str
    stamps: float
    rewards_ready: int
    rewards: int
    events: list[EventOut]


class JoinInfoOut(BaseModel):
    tenant_name: str
    program: PublicProgram


class JoinIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    phone: str = Field(default="", max_length=30)

    @field_validator("name", "phone")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()


class JoinedOut(BaseModel):
    token: str
