"""Стереть все данные чайханы, кроме владельцев и категорий — для «Удалить чайхану» в админке.
Таблицы удаляются по порядку, чтобы не нарушить связи. Добавили новую таблицу с tenant_id — допишите её сюда."""
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.permissions import OWNER
from app.modules.guests.models import Guest, GuestPayment
from app.modules.inventory.models import Inventory, InventoryLine
from app.modules.journal.models import ActionLog, LoginLog
from app.modules.kazan.models import KazanBatch, KazanItem
from app.modules.kitchen.models import KitchenItem, KitchenTicket
from app.modules.loyalty.models import LoyaltyCard, LoyaltyEvent, LoyaltyProgram, LoyaltyProgramDish
from app.modules.menu.models import ComboItem, Dish, RecipeItem
from app.modules.money.models import Transaction
from app.modules.notifications.models import Message
from app.modules.payroll.models import PayEntry
from app.modules.reservations.models import Reservation
from app.modules.sales.models import Sale
from app.modules.shifts.models import ShiftClose
from app.modules.stock.models import Product, StockMove
from app.modules.suppliers.models import Supplier, SupplierPayment
from app.modules.tables.models import DiningTable, TableOrder, TableOrderItem
from app.modules.users.models import User


def wipe(db: Session, tenant_id: int) -> None:
    owners = select(User.id).where(User.tenant_id == tenant_id, User.role == OWNER, User.is_deleted.is_(False))
    tenant_dishes = select(Dish.id).where(Dish.tenant_id == tenant_id)
    programs = select(LoyaltyProgram.id).where(LoyaltyProgram.tenant_id == tenant_id)
    tickets = select(KitchenTicket.id).where(KitchenTicket.tenant_id == tenant_id)
    db.execute(delete(KitchenItem).where(KitchenItem.ticket_id.in_(tickets)))
    db.execute(delete(KitchenTicket).where(KitchenTicket.tenant_id == tenant_id))
    kazans = select(KazanBatch.id).where(KazanBatch.tenant_id == tenant_id)
    db.execute(delete(KazanItem).where(KazanItem.kazan_id.in_(kazans)))
    db.execute(delete(Reservation).where(Reservation.tenant_id == tenant_id))
    db.execute(delete(Message).where(Message.tenant_id == tenant_id))
    db.execute(delete(ShiftClose).where(ShiftClose.tenant_id == tenant_id))
    db.execute(delete(PayEntry).where(PayEntry.tenant_id == tenant_id))
    invs = select(Inventory.id).where(Inventory.tenant_id == tenant_id)
    db.execute(delete(InventoryLine).where(InventoryLine.inventory_id.in_(invs)))
    db.execute(delete(Inventory).where(Inventory.tenant_id == tenant_id))
    orders = select(TableOrder.id).where(TableOrder.tenant_id == tenant_id)
    db.execute(delete(TableOrderItem).where(TableOrderItem.order_id.in_(orders)))
    db.execute(delete(TableOrder).where(TableOrder.tenant_id == tenant_id))
    db.execute(delete(DiningTable).where(DiningTable.tenant_id == tenant_id))
    for model in (LoyaltyEvent, LoyaltyCard):  # карты гостей — раньше блюд и продаж
        db.execute(delete(model).where(model.tenant_id == tenant_id))
    db.execute(delete(LoyaltyProgramDish).where(LoyaltyProgramDish.program_id.in_(programs)))
    db.execute(delete(LoyaltyProgram).where(LoyaltyProgram.tenant_id == tenant_id))
    db.execute(delete(ComboItem).where(ComboItem.combo_id.in_(tenant_dishes)))  # сначала состав комбо и рецепты
    db.execute(delete(RecipeItem).where(RecipeItem.dish_id.in_(tenant_dishes)))
    for model in (ActionLog, LoginLog, GuestPayment, SupplierPayment, StockMove, KazanBatch, Sale, Transaction, Dish,
                  Product, Guest, Supplier):
        db.execute(delete(model).where(model.tenant_id == tenant_id))
    db.execute(delete(User).where(User.tenant_id == tenant_id, User.id.not_in(owners)))
    db.flush()
