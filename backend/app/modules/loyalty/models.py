"""Карты гостей со штампами. Чайхана создаёт карту (например «Чайная карта: 6 чайников → 7-й в подарок»)
и выбирает, за какие блюда ставится штамп. Гость получает свою карту в телефоне (ссылка или QR),
штампы ставятся сами при продаже, когда кассир указал карту гостя."""
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, CreatedAtMixin
from app.modules.menu.models import Dish
from app.modules.users.models import User

THEMES = ("cobalt", "saffron", "pomegranate", "emerald", "night")  # цвет карты

STAMP = "stamp"  # штамп (за продажу или вручную)
UNSTAMP = "unstamp"  # штамп убрали (вручную или удалили продажу)
REDEEM = "redeem"  # выдали подарок
JOIN = "join"  # гость получил карту


class LoyaltyProgram(CreatedAtMixin, Base):
    """Вид карты: сколько штампов до подарка, какой подарок, за какие блюда штамп."""

    __tablename__ = "loyalty_programs"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    name_ru: Mapped[str] = mapped_column(String(60))
    name_tj: Mapped[str] = mapped_column(String(60))
    stamps_needed: Mapped[int] = mapped_column()
    reward_ru: Mapped[str] = mapped_column(String(80))
    reward_tj: Mapped[str] = mapped_column(String(80))
    # Блюдо-подарок: при выдаче его продукты списываются со склада (необязательно)
    reward_dish_id: Mapped[int | None] = mapped_column(ForeignKey("dishes.id", name="fk_loyalty_programs_reward_dish"))
    theme: Mapped[str] = mapped_column(String(20), default="cobalt")
    join_token: Mapped[str] = mapped_column(String(40), unique=True)  # QR на стойке: гость сам берёт карту
    is_active: Mapped[bool] = mapped_column(default=True)

    dishes: Mapped[list["LoyaltyProgramDish"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="LoyaltyProgramDish.id")
    reward_dish: Mapped[Dish | None] = relationship(lazy="joined")


class LoyaltyProgramDish(Base):
    """Блюдо, за которое ставится штамп (1 порция = 1 штамп, ½ порции = ½ штампа)."""

    __tablename__ = "loyalty_program_dishes"
    __table_args__ = (UniqueConstraint("program_id", "dish_id", name="uq_loyalty_program_dish"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("loyalty_programs.id", ondelete="CASCADE"), index=True)
    dish_id: Mapped[int] = mapped_column(ForeignKey("dishes.id", ondelete="CASCADE"), index=True)

    dish: Mapped[Dish] = relationship(lazy="joined")


class LoyaltyCard(CreatedAtMixin, Base):
    """Карта конкретного гостя. token — секретная ссылка на карту, code — 6 цифр, чтобы кассир ввёл вручную."""

    __tablename__ = "loyalty_cards"
    __table_args__ = (UniqueConstraint("tenant_id", "code", name="uq_loyalty_cards_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("loyalty_programs.id"), index=True)
    token: Mapped[str] = mapped_column(String(40), unique=True)
    code: Mapped[str] = mapped_column(String(6))
    name: Mapped[str] = mapped_column(String(60))
    phone: Mapped[str] = mapped_column(String(30), default="")
    # Штампы считаем в половинках (½ порции = ½ штампа): 2 половинки = 1 штамп
    halves: Mapped[int] = mapped_column(default=0)  # сейчас на карте
    total_halves: Mapped[int] = mapped_column(default=0)  # всего за всё время
    rewards: Mapped[int] = mapped_column(default=0)  # сколько подарков выдали
    last_visit_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(default=True)

    program: Mapped[LoyaltyProgram] = relationship(lazy="joined")


class LoyaltyEvent(CreatedAtMixin, Base):
    """История карты: штампы, подарки. halves — в половинках штампа (2 = один штамп)."""

    __tablename__ = "loyalty_events"
    __table_args__ = (Index("ix_loyalty_events_card", "card_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"))
    card_id: Mapped[int] = mapped_column(ForeignKey("loyalty_cards.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(10))
    halves: Mapped[int] = mapped_column(default=0)
    sale_id: Mapped[int | None] = mapped_column(
        ForeignKey("sales.id", ondelete="SET NULL", name="fk_loyalty_events_sale"), index=True)
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    amount: Mapped[int | None] = mapped_column(BigInteger)  # сумма чека (для статистики)

    author: Mapped[User | None] = relationship(lazy="joined")
