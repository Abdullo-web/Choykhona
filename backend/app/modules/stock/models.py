"""Склад: товары и движения (приход, расход, списание; продажи — с этапа 8).
Остаток товара = приходы − расходы − списания. Количество — до 3 знаков после запятой."""
from datetime import date
from decimal import Decimal

from sqlalchemy import BigInteger, Date, ForeignKey, Index, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, CreatedAtMixin
from app.modules.suppliers.models import Supplier
from app.modules.users.models import User

UNITS = ("kg", "g", "l", "pcs", "pack", "box", "sack")  # кг, г, л, шт, пачка, коробка, мешок

IN = "in"  # приход
SALE = "sale"  # списание по рецептам при продаже
OUT = "out"  # расход
WRITEOFF = "writeoff"  # списание
COOK = "cook"  # повар заложил казан: продукты списаны при варке (при продаже блюда — уже нет)
OUTGOING = (OUT, WRITEOFF)
QTY = Numeric(14, 3)


class Product(CreatedAtMixin, Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    name_ru: Mapped[str] = mapped_column(String(80))
    name_tj: Mapped[str] = mapped_column(String(80))
    unit: Mapped[str] = mapped_column(String(10))
    min_qty: Mapped[Decimal] = mapped_column(QTY, default=Decimal(0))  # для напоминания «мало»
    shelf_days: Mapped[int | None] = mapped_column()  # срок хранения в днях, пусто — не портится
    last_price: Mapped[int | None] = mapped_column(BigInteger)  # последняя цена закупки, дирамы за единицу
    is_active: Mapped[bool] = mapped_column(default=True)  # «Активен / Скрыт»


class StockMove(CreatedAtMixin, Base):
    __tablename__ = "stock_moves"
    __table_args__ = (
        Index("ix_stock_moves_tenant_date", "tenant_id", "date"),
        Index("ix_stock_moves_product", "product_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    type: Mapped[str] = mapped_column(String(10))  # in | out | writeoff | sale
    qty: Mapped[Decimal] = mapped_column(QTY)  # всегда > 0
    unit_price: Mapped[int | None] = mapped_column(BigInteger)  # только у прихода, дирамы
    total: Mapped[int | None] = mapped_column(BigInteger)  # количество × цена, дирамы
    date: Mapped[date] = mapped_column(Date)
    comment: Mapped[str] = mapped_column(String(200), default="")  # для списания — причина
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    # Расход «Закупка продуктов», записанный вместе с приходом (удаляется вместе с ним)
    transaction_id: Mapped[int | None] = mapped_column(ForeignKey("transactions.id"), index=True)
    photo: Mapped[str | None] = mapped_column(String(120))  # фото чека, путь внутри data/uploads
    # Поставщик (необязательно). Долг по закупке = total − paid_amount.
    supplier_id: Mapped[int | None] = mapped_column(ForeignKey("suppliers.id"), index=True)
    paid_amount: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")  # сколько отдали сразу
    # Продажа, по которой списано (удаляется только вместе с продажей)
    sale_id: Mapped[int | None] = mapped_column(ForeignKey("sales.id"), index=True)
    kazan_id: Mapped[int | None] = mapped_column(ForeignKey("kazan_batches.id", name="fk_stock_moves_kazan"), index=True)

    product: Mapped[Product] = relationship(lazy="joined")
    author: Mapped[User] = relationship(lazy="joined")
    supplier: Mapped[Supplier | None] = relationship(lazy="joined")
