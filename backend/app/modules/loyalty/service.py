"""Правила карт гостей.
- Штамп ставится сам при продаже: 1 порция блюда из списка карты = 1 штамп, ½ порции = ½ штампа.
- Набрал нужное число штампов — можно выдать подарок; штампы сверх нормы переходят дальше.
- Удалили продажу — её штампы снимаются с карты.
- Вручную ставить или убирать штампы может только тот, у кого право «Карты гостей» (кассир — только через продажу)."""
import secrets
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.core.business_dates import today_for
from app.core.dependencies import has_permission
from app.modules.journal.actions import log_action
from app.modules.loyalty.models import JOIN, REDEEM, STAMP, UNSTAMP, LoyaltyCard, LoyaltyEvent, LoyaltyProgram, LoyaltyProgramDish
from app.modules.loyalty.repository import CardRepository, EventRepository, ProgramRepository
from app.modules.loyalty.schemas import (
    CardDetailOut, CardIn, CardOut, CardUpdate, DishShort, EventOut, JoinIn, JoinInfoOut, ProgramIn, ProgramOut,
    PublicCardOut, PublicProgram, SaleStamps, StampIn,
)
from app.modules.menu.models import Dish
from app.modules.menu.repository import DishRepository
from app.modules.menu.service import usage_per_portion
from app.modules.sales.models import STAFF, Sale
from app.modules.stock.models import WRITEOFF, StockMove
from app.modules.stock.repository import ProductRepository, StockMoveRepository
from app.modules.tenants.models import Tenant
from app.modules.users.models import User

THOUSANDTH = Decimal("0.001")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _dish(d: Dish) -> DishShort:
    return DishShort(id=d.id, name_ru=d.name_ru, name_tj=d.name_tj)


def manages(user: User) -> bool:
    return has_permission(user, "loyalty")


# ---------- Виды карт ----------

def _program_out(actor: User, p: LoyaltyProgram, stats: dict[int, tuple[int, int]]) -> ProgramOut:
    cards, rewards = stats.get(p.id, (0, 0))
    return ProgramOut(
        id=p.id, name_ru=p.name_ru, name_tj=p.name_tj, stamps_needed=p.stamps_needed, reward_ru=p.reward_ru,
        reward_tj=p.reward_tj, reward_dish=_dish(p.reward_dish) if p.reward_dish else None, theme=p.theme,
        join_token=p.join_token if manages(actor) else None, is_active=p.is_active,
        dishes=[_dish(item.dish) for item in p.dishes], cards=cards, rewards_given=rewards,
    )


def list_programs(db: Session, actor: User) -> list[ProgramOut]:
    repo = ProgramRepository(db)
    stats = repo.stats(actor.tenant_id)
    programs = repo.list(actor.tenant_id)
    if not manages(actor):  # кассиру — только действующие (чтобы выдать карту)
        programs = [p for p in programs if p.is_active]
    return [_program_out(actor, p, stats) for p in programs]


def _check_dishes(db: Session, actor: User, data: ProgramIn) -> None:
    dishes = DishRepository(db)
    for dish_id in [*data.dish_ids, *([data.reward_dish_id] if data.reward_dish_id else [])]:
        if not dishes.get(actor.tenant_id, dish_id):
            raise AppError(422, "dish_invalid")


def _apply(program: LoyaltyProgram, data: ProgramIn) -> None:
    for field in ("name_ru", "name_tj", "stamps_needed", "reward_ru", "reward_tj", "reward_dish_id", "theme",
                  "is_active"):
        setattr(program, field, getattr(data, field))
    current = {item.dish_id: item for item in program.dishes}
    program.dishes = [current.get(dish_id) or LoyaltyProgramDish(dish_id=dish_id) for dish_id in data.dish_ids]


def _log_program(db: Session, actor: User, kind: str, program: LoyaltyProgram) -> None:
    log_action(db, actor, kind, {
        "name_ru": program.name_ru, "name_tj": program.name_tj, "stamps": program.stamps_needed,
        "reward_ru": program.reward_ru, "reward_tj": program.reward_tj, "active": program.is_active,
    })


def create_program(db: Session, actor: User, data: ProgramIn) -> ProgramOut:
    _check_dishes(db, actor, data)
    program = LoyaltyProgram(tenant_id=actor.tenant_id, join_token=secrets.token_urlsafe(16))
    _apply(program, data)
    ProgramRepository(db).add(program)
    _log_program(db, actor, "loyalty_program_create", program)
    db.commit()
    db.refresh(program)
    return _program_out(actor, program, {})


def update_program(db: Session, actor: User, program_id: int, data: ProgramIn) -> ProgramOut:
    repo = ProgramRepository(db)
    program = repo.get(actor.tenant_id, program_id)
    if not program:
        raise AppError(404, "not_found")
    _check_dishes(db, actor, data)
    _apply(program, data)
    _log_program(db, actor, "loyalty_program_update", program)
    db.commit()
    db.refresh(program)
    return _program_out(actor, program, repo.stats(actor.tenant_id))


# ---------- Карты гостей ----------

def _stamps(halves: int) -> float:
    return halves / 2


def _card_out(card: LoyaltyCard) -> CardOut:
    p = card.program
    return CardOut(
        id=card.id, program_id=p.id, program_name_ru=p.name_ru, program_name_tj=p.name_tj, theme=p.theme,
        token=card.token, code=card.code, name=card.name, phone=card.phone, stamps=_stamps(card.halves),
        stamps_needed=p.stamps_needed, rewards_ready=card.halves // (p.stamps_needed * 2),
        total_stamps=_stamps(card.total_halves), rewards=card.rewards, last_visit_at=card.last_visit_at,
        created_at=card.created_at, is_active=card.is_active,
    )


def _event_out(e: LoyaltyEvent) -> EventOut:
    return EventOut(kind=e.kind, stamps=_stamps(e.halves), created_at=e.created_at,
                    author_name=e.author.name if e.author else None, amount=e.amount)


def list_cards(db: Session, actor: User, program_id: int | None, q: str, include_hidden: bool) -> list[CardOut]:
    q = q.strip()
    # Кассир ищет карту гостя только по запросу (имя, телефон, 6 цифр) — весь список видит управляющий
    if not manages(actor) and len(q) < 2:
        return []
    cards = CardRepository(db).list(actor.tenant_id, program_id, q, include_hidden and manages(actor),
                                    limit=200 if manages(actor) else 10)
    return [_card_out(c) for c in cards]


def find_by_token(db: Session, actor: User, token: str) -> CardOut:
    """Кассир отсканировал QR с карты гостя."""
    card = CardRepository(db).by_token(token.strip().rstrip("/").split("/")[-1])
    if not card or card.tenant_id != actor.tenant_id or not card.is_active:
        raise AppError(404, "card_not_found")
    return _card_out(card)


def _new_code(repo: CardRepository, tenant_id: int) -> str:
    while True:
        code = f"{secrets.randbelow(900000) + 100000}"
        if not repo.code_taken(tenant_id, code):
            return code


def _make_card(db: Session, tenant_id: int, program: LoyaltyProgram, name: str, phone: str,
               author: User | None) -> LoyaltyCard:
    if not name:
        raise AppError(422, "name_required")
    repo = CardRepository(db)
    card = repo.add(LoyaltyCard(tenant_id=tenant_id, program_id=program.id, token=secrets.token_urlsafe(16),
                                code=_new_code(repo, tenant_id), name=name, phone=phone))
    EventRepository(db).add(LoyaltyEvent(tenant_id=tenant_id, card_id=card.id, kind=JOIN,
                                         author_id=author.id if author else None))
    return card


def create_card(db: Session, actor: User, data: CardIn) -> CardOut:
    program = ProgramRepository(db).get(actor.tenant_id, data.program_id)
    if not program or not program.is_active:
        raise AppError(422, "program_invalid")
    card = _make_card(db, actor.tenant_id, program, data.name, data.phone, actor)
    log_action(db, actor, "loyalty_card_create", {"name": card.name, "program_ru": program.name_ru,
                                                  "program_tj": program.name_tj}, change=False)
    db.commit()
    db.refresh(card)
    return _card_out(card)


def _visible_card(db: Session, actor: User, card_id: int, lock: bool = False) -> LoyaltyCard:
    card = CardRepository(db).get(actor.tenant_id, card_id, lock=lock)
    if not card or (not card.is_active and not manages(actor)):
        raise AppError(404, "not_found")
    return card


def card_detail(db: Session, actor: User, card_id: int) -> CardDetailOut:
    card = _visible_card(db, actor, card_id)
    events = EventRepository(db).for_card(card.id)
    return CardDetailOut(**_card_out(card).model_dump(), events=[_event_out(e) for e in events])


def update_card(db: Session, actor: User, card_id: int, data: CardUpdate) -> CardOut:
    card = _visible_card(db, actor, card_id)
    if data.name is not None:
        if not data.name.strip():
            raise AppError(422, "name_required")
        card.name = data.name.strip()
    if data.phone is not None:
        card.phone = data.phone.strip()
    if data.is_active is not None:
        card.is_active = data.is_active
    log_action(db, actor, "loyalty_card_update", {"name": card.name, "active": card.is_active})
    db.commit()
    db.refresh(card)
    return _card_out(card)


def manual_stamps(db: Session, actor: User, card_id: int, data: StampIn) -> CardOut:
    card = _visible_card(db, actor, card_id, lock=True)
    halves = data.count * 2
    if halves < 0:
        halves = -min(-halves, card.halves)
        if halves == 0:
            raise AppError(422, "no_stamps")
    card.halves += halves
    card.total_halves = max(0, card.total_halves + halves)
    if halves > 0:
        card.last_visit_at = _now()
    EventRepository(db).add(LoyaltyEvent(tenant_id=actor.tenant_id, card_id=card.id, author_id=actor.id,
                                         kind=STAMP if halves > 0 else UNSTAMP, halves=abs(halves)))
    log_action(db, actor, "loyalty_stamp", {"name": card.name, "count": halves / 2}, change=halves < 0)
    db.commit()
    db.refresh(card)
    return _card_out(card)


def redeem(db: Session, actor: User, card_id: int) -> CardOut:
    """Выдать подарок. Если у карты есть блюдо-подарок — его продукты списываются со склада."""
    card = _visible_card(db, actor, card_id, lock=True)
    program = card.program
    need = program.stamps_needed * 2
    if card.halves < need:
        raise AppError(422, "not_enough_stamps")
    card.halves -= need
    card.rewards += 1
    EventRepository(db).add(LoyaltyEvent(tenant_id=actor.tenant_id, card_id=card.id, author_id=actor.id,
                                         kind=REDEEM, halves=need))
    if program.reward_dish:
        _write_off_gift(db, actor, program.reward_dish, card.name)
    log_action(db, actor, "loyalty_redeem", {"name": card.name, "reward_ru": program.reward_ru,
                                             "reward_tj": program.reward_tj}, change=False)
    db.commit()
    db.refresh(card)
    return _card_out(card)


def _write_off_gift(db: Session, actor: User, dish: Dish, guest_name: str) -> None:
    moves = StockMoveRepository(db)
    products = ProductRepository(db)
    today = today_for(actor)
    for product_id, (product, per) in sorted(usage_per_portion(dish).items()):
        qty = per.quantize(THOUSANDTH, rounding=ROUND_HALF_UP)
        products.get(actor.tenant_id, product_id, lock=True)
        written = min(qty, max(moves.remaining(product_id), Decimal(0)))
        if written > 0:
            moves.add(StockMove(tenant_id=actor.tenant_id, product_id=product_id, type=WRITEOFF, qty=written,
                                date=today, author_id=actor.id,
                                comment=f"Подарок по карте: {dish.name_ru} — {guest_name}"[:200]))


# ---------- Связь с продажей ----------

def stamp_for_sale(db: Session, actor: User, card_id: int, sale: Sale) -> SaleStamps | None:
    """Вызывается из продажи до commit. Обед персонала штампов не даёт."""
    if sale.kind == STAFF:
        return None
    card = CardRepository(db).get(actor.tenant_id, card_id, lock=True)
    if not card or not card.is_active:
        raise AppError(422, "card_not_found")
    program = card.program
    halves = 0
    if program.is_active:
        dish_ids = {item.dish_id for item in program.dishes}
        halves = sum(line.qty * (1 if line.half else 2) for line in sale.lines if line.dish_id in dish_ids)
    card.last_visit_at = _now()
    if halves:
        card.halves += halves
        card.total_halves += halves
        EventRepository(db).add(LoyaltyEvent(tenant_id=actor.tenant_id, card_id=card.id, kind=STAMP, halves=halves,
                                             sale_id=sale.id, author_id=actor.id, amount=sale.total))
    return SaleStamps(card_id=card.id, name=card.name, added=_stamps(halves), stamps=_stamps(card.halves),
                      stamps_needed=program.stamps_needed,
                      rewards_ready=card.halves // (program.stamps_needed * 2))


def unstamp_for_sale(db: Session, tenant_id: int, sale_id: int) -> None:
    """Продажу удалили — снимаем её штампы (если подарок уже выдали — сколько осталось на карте)."""
    events = EventRepository(db)
    cards = CardRepository(db)
    for event in events.stamps_for_sale(sale_id):
        card = cards.get(tenant_id, event.card_id, lock=True)
        if not card:
            continue
        removed = min(event.halves, card.halves)
        card.halves -= removed
        card.total_halves = max(0, card.total_halves - event.halves)
        events.add(LoyaltyEvent(tenant_id=tenant_id, card_id=card.id, kind=UNSTAMP, halves=removed,
                                author_id=None))


# ---------- Для гостя (без входа) ----------

def _public_program(p: LoyaltyProgram) -> PublicProgram:
    return PublicProgram(name_ru=p.name_ru, name_tj=p.name_tj, stamps_needed=p.stamps_needed, reward_ru=p.reward_ru,
                         reward_tj=p.reward_tj, theme=p.theme, dishes=[_dish(i.dish) for i in p.dishes])


def _tenant(db: Session, tenant_id: int) -> Tenant | None:
    tenant = db.get(Tenant, tenant_id)
    return tenant if tenant and tenant.is_active else None


def public_card(db: Session, token: str) -> PublicCardOut:
    card = CardRepository(db).by_token(token)
    tenant = _tenant(db, card.tenant_id) if card else None
    if not card or not card.is_active or not tenant:
        raise AppError(404, "card_not_found")
    events = [e for e in EventRepository(db).for_card(card.id, limit=15)]
    return PublicCardOut(
        tenant_name=tenant.name, program=_public_program(card.program), name=card.name, code=card.code,
        stamps=_stamps(card.halves), rewards_ready=card.halves // (card.program.stamps_needed * 2),
        rewards=card.rewards,
        events=[EventOut(kind=e.kind, stamps=_stamps(e.halves), created_at=e.created_at, author_name=None, amount=None)
                for e in events],
    )


def _joinable(db: Session, token: str) -> tuple[LoyaltyProgram, Tenant]:
    program = ProgramRepository(db).by_join_token(token)
    tenant = _tenant(db, program.tenant_id) if program else None
    if not program or not program.is_active or not tenant:
        raise AppError(404, "program_not_found")
    return program, tenant


def join_info(db: Session, token: str) -> JoinInfoOut:
    program, tenant = _joinable(db, token)
    return JoinInfoOut(tenant_name=tenant.name, program=_public_program(program))


def join(db: Session, token: str, data: JoinIn) -> str:
    program, tenant = _joinable(db, token)
    card = _make_card(db, tenant.id, program, data.name, data.phone, None)
    db.commit()
    return card.token
