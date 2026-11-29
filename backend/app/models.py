"""Список всех моделей. Нужен Alembic, чтобы он видел все таблицы."""
from app.modules.categories.models import Category
from app.modules.guests.models import Guest, GuestPayment
from app.modules.journal.models import ActionLog, LoginLog
from app.modules.loyalty.models import LoyaltyCard, LoyaltyEvent, LoyaltyProgram, LoyaltyProgramDish
from app.modules.menu.models import ComboItem, Dish, RecipeItem
from app.modules.money.models import Transaction
from app.modules.sales.models import Sale, SaleLine
from app.modules.stock.models import Product, StockMove
from app.modules.suppliers.models import Supplier, SupplierPayment
from app.modules.tenants.models import Tenant
from app.modules.users.models import User

__all__ = ["ActionLog", "LoyaltyCard", "LoyaltyEvent", "LoyaltyProgram", "LoyaltyProgramDish", "Category", "ComboItem", "Dish", "Guest", "GuestPayment", "LoginLog", "RecipeItem", "Sale", "SaleLine", "Product", "StockMove", "Supplier", "SupplierPayment", "Tenant", "Transaction", "User"]
