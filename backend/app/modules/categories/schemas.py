"""Проверка данных категорий."""
from typing import Literal

from pydantic import BaseModel, Field, field_validator

CategoryType = Literal["income", "expense"]


def _name(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("name_required")
    return value


class CategoryCreate(BaseModel):
    type: CategoryType
    name_ru: str = Field(max_length=80)
    name_tj: str = Field(max_length=80)

    _ru = field_validator("name_ru")(_name)
    _tj = field_validator("name_tj")(_name)


class CategoryUpdate(BaseModel):
    name_ru: str | None = Field(default=None, max_length=80)
    name_tj: str | None = Field(default=None, max_length=80)
    is_hidden: bool | None = None

    _ru = field_validator("name_ru")(lambda v: None if v is None else _name(v))
    _tj = field_validator("name_tj")(lambda v: None if v is None else _name(v))


class CategoryOut(BaseModel):
    id: int
    type: CategoryType
    name_ru: str
    name_tj: str
    code: str | None
    is_system: bool
    is_hidden: bool

    model_config = {"from_attributes": True}
