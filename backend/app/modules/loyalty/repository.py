"""Работа с таблицами карт гостей. Всё — внутри своей чайханы (кроме поиска по секретной ссылке для гостя)."""
from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.modules.loyalty.models import STAMP, LoyaltyCard, LoyaltyEvent, LoyaltyProgram


class ProgramRepository:
    def __init__(self, db: Session):
        self.db = db

    def list(self, tenant_id: int) -> list[LoyaltyProgram]:
        query = select(LoyaltyProgram).where(LoyaltyProgram.tenant_id == tenant_id)
        return list(self.db.scalars(query.order_by(LoyaltyProgram.is_active.desc(), LoyaltyProgram.id)))

    def get(self, tenant_id: int, program_id: int) -> LoyaltyProgram | None:
        return self.db.scalar(select(LoyaltyProgram).where(
            LoyaltyProgram.id == program_id, LoyaltyProgram.tenant_id == tenant_id))

    def by_join_token(self, token: str) -> LoyaltyProgram | None:
        return self.db.scalar(select(LoyaltyProgram).where(LoyaltyProgram.join_token == token))

    def add(self, program: LoyaltyProgram) -> LoyaltyProgram:
        self.db.add(program)
        self.db.flush()
        return program

    def stats(self, tenant_id: int) -> dict[int, tuple[int, int]]:
        """По каждому виду карты: (сколько карт, сколько подарков выдано)."""
        query = (
            select(LoyaltyCard.program_id, func.count(), func.coalesce(func.sum(LoyaltyCard.rewards), 0))
            .where(LoyaltyCard.tenant_id == tenant_id, LoyaltyCard.is_active.is_(True))
            .group_by(LoyaltyCard.program_id)
        )
        return {row[0]: (int(row[1]), int(row[2])) for row in self.db.execute(query)}


class CardRepository:
    def __init__(self, db: Session):
        self.db = db

    def list(self, tenant_id: int, program_id: int | None, q: str, include_hidden: bool,
             limit: int = 200) -> list[LoyaltyCard]:
        query = select(LoyaltyCard).where(LoyaltyCard.tenant_id == tenant_id)
        if program_id:
            query = query.where(LoyaltyCard.program_id == program_id)
        if not include_hidden:
            query = query.where(LoyaltyCard.is_active.is_(True))
        if q:
            like = f"%{q.lower()}%"
            query = query.where(or_(func.lower(LoyaltyCard.name).like(like), LoyaltyCard.phone.like(f"%{q}%"),
                                    LoyaltyCard.code == q))
        order = (LoyaltyCard.last_visit_at.desc().nulls_last(), LoyaltyCard.id.desc())
        return list(self.db.scalars(query.order_by(*order).limit(limit)))

    def get(self, tenant_id: int, card_id: int, lock: bool = False) -> LoyaltyCard | None:
        query = select(LoyaltyCard).where(LoyaltyCard.id == card_id, LoyaltyCard.tenant_id == tenant_id)
        if lock:
            query = query.with_for_update(of=LoyaltyCard)
        return self.db.scalar(query)

    def by_token(self, token: str) -> LoyaltyCard | None:
        return self.db.scalar(select(LoyaltyCard).where(LoyaltyCard.token == token))

    def code_taken(self, tenant_id: int, code: str) -> bool:
        return self.db.scalar(select(LoyaltyCard.id).where(
            LoyaltyCard.tenant_id == tenant_id, LoyaltyCard.code == code)) is not None

    def add(self, card: LoyaltyCard) -> LoyaltyCard:
        self.db.add(card)
        self.db.flush()
        return card


class EventRepository:
    def __init__(self, db: Session):
        self.db = db

    def add(self, event: LoyaltyEvent) -> LoyaltyEvent:
        self.db.add(event)
        return event

    def for_card(self, card_id: int, limit: int = 50) -> list[LoyaltyEvent]:
        query = select(LoyaltyEvent).where(LoyaltyEvent.card_id == card_id)
        return list(self.db.scalars(query.order_by(LoyaltyEvent.created_at.desc(), LoyaltyEvent.id.desc()).limit(limit)))

    def stamps_for_sale(self, sale_id: int) -> list[LoyaltyEvent]:
        return list(self.db.scalars(select(LoyaltyEvent).where(
            LoyaltyEvent.sale_id == sale_id, LoyaltyEvent.kind == STAMP)))
