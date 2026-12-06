"""Данные AI-помощника (кнопка в нижнем углу)."""
from typing import Literal

from pydantic import BaseModel, Field


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(max_length=2000)


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    lang: Literal["ru", "tj"] = "ru"
    history: list[Turn] = Field(default_factory=list, max_length=6)  # последние реплики — чтобы понимал «а как это сделать?»


class AskOut(BaseModel):
    answer: str
    links: list[str]  # адреса экранов для кнопок «Открыть …»
    source: Literal["ai", "search"]  # ai — ответил AI; search — нашли в инструкции без AI


class StatusOut(BaseModel):
    ai: bool  # подключён ли AI
