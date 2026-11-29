"""Таблица категорий доходов и расходов (у каждой чайханы свой список)."""
from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, CreatedAtMixin

INCOME = "income"
EXPENSE = "expense"

# Коды категорий, на которые опирается программа (продажи, закупки)
CODE_HALL_REVENUE = "hall_revenue"  # «Выручка зала» — продажи и оплата долгов гостей
CODE_PURCHASE = "purchase"  # «Закупка продуктов» — приход товара и оплата поставщикам (системная)


class Category(CreatedAtMixin, Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    type: Mapped[str] = mapped_column(String(10))  # income | expense
    name_ru: Mapped[str] = mapped_column(String(80))
    name_tj: Mapped[str] = mapped_column(String(80))
    code: Mapped[str | None] = mapped_column(String(30))  # для категорий, нужных программе
    is_system: Mapped[bool] = mapped_column(default=False)  # нельзя скрыть и изменить тип
    is_hidden: Mapped[bool] = mapped_column(default=False)
    position: Mapped[int] = mapped_column(default=0)  # порядок в списке
