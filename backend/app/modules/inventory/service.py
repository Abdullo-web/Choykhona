"""Правила инвентаризации. Пересчёт проводится одним действием: для каждого товара с разницей пишется
движение склада (списание «Инвентаризация» или приход без цены), а сам пересчёт сохраняется для истории."""
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.common.numbers import round_dirams
from app.core.business_dates import today_for
from app.core.dependencies import has_permission
from app.modules.inventory.models import Inventory, InventoryLine
from app.modules.inventory.schemas import InventoryIn, InventoryOut, LineOut
from app.modules.journal.actions import log_action
from app.modules.stock.models import IN, WRITEOFF, StockMove
from app.modules.stock.repository import ProductRepository, StockMoveRepository
from app.modules.users.models import User

THOUSANDTH = Decimal("0.001")


def _out(actor: User, inv: Inventory) -> InventoryOut:
    prices = has_permission(actor, "stock.prices")
    lines, loss = [], 0
    for line in inv.lines:
        diff = line.counted - line.expected
        value = round_dirams(diff * line.price) if line.price is not None else None
        if value is not None and value < 0:
            loss += -value
        lines.append(LineOut(product_id=line.product_id, name_ru=line.product.name_ru, name_tj=line.product.name_tj,
                             unit=line.product.unit, expected=float(line.expected), counted=float(line.counted),
                             difference=float(diff), value=value if prices else None))
    return InventoryOut(id=inv.id, date=inv.date, created_at=inv.created_at, author_name=inv.author.name,
                        comment=inv.comment, lines=lines, changed=sum(1 for l in lines if l.difference),
                        loss_value=loss if prices else None)


def create(db: Session, actor: User, data: InventoryIn) -> InventoryOut:
    products = ProductRepository(db)
    moves = StockMoveRepository(db)
    today = today_for(actor)
    inv = Inventory(tenant_id=actor.tenant_id, date=today, author_id=actor.id, comment=data.comment.strip())
    db.add(inv)
    db.flush()
    seen = set()
    for item in sorted(data.lines, key=lambda l: l.product_id):  # блокируем товары по порядку
        if item.product_id in seen:
            continue
        seen.add(item.product_id)
        product = products.get(actor.tenant_id, item.product_id, lock=True)
        if not product:
            raise AppError(422, "product_invalid")
        expected = moves.remaining(product.id)
        counted = item.counted.quantize(THOUSANDTH, rounding=ROUND_HALF_UP)
        diff = counted - expected
        line = InventoryLine(product_id=product.id, expected=expected, counted=counted, price=product.last_price)
        if diff:
            move = moves.add(StockMove(tenant_id=actor.tenant_id, product_id=product.id, type=IN if diff > 0 else WRITEOFF,
                                       qty=abs(diff), date=today, author_id=actor.id,
                                       comment=f"Инвентаризация №{inv.id}"))
            line.move_id = move.id
        inv.lines.append(line)
    db.flush()
    db.refresh(inv)
    result = _out(actor, inv)
    log_action(db, actor, "inventory", {"changed": result.changed, "count": len(result.lines),
                                        "loss": result.loss_value}, change=False)
    db.commit()
    return result


def list_inventories(db: Session, actor: User, limit: int = 20) -> list[InventoryOut]:
    query = select(Inventory).where(Inventory.tenant_id == actor.tenant_id).order_by(Inventory.created_at.desc()).limit(limit)
    return [_out(actor, inv) for inv in db.scalars(query)]
