"""kitchen: экран кухни (тикеты повара) и галочка блюда «Готовит кухня»

Revision ID: c1e3a5b7d9f0
Revises: b9d1f3a5c7e8
Create Date: 2026-12-05 12:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'c1e3a5b7d9f0'
down_revision: str | None = 'b9d1f3a5c7e8'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('dishes', sa.Column('to_kitchen', sa.Boolean(), server_default='true', nullable=False))
    # Чай и напитки кухня не готовит
    op.execute("UPDATE dishes SET to_kitchen = false WHERE section IN ('tea', 'drinks')")
    op.create_table(
        'kitchen_tickets',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('tenant_id', sa.Integer(), sa.ForeignKey('tenants.id'), nullable=False),
        sa.Column('number', sa.Integer(), nullable=False),
        sa.Column('label', sa.String(60), nullable=False),
        sa.Column('source', sa.String(10), nullable=False),
        sa.Column('status', sa.String(10), nullable=False),
        sa.Column('note', sa.String(200), nullable=False),
        sa.Column('author_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('table_order_id', sa.Integer(), sa.ForeignKey('table_orders.id', ondelete='SET NULL'), nullable=True),
        sa.Column('sale_id', sa.Integer(), sa.ForeignKey('sales.id', ondelete='CASCADE'), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('ready_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_kitchen_tenant_created', 'kitchen_tickets', ['tenant_id', 'created_at'])
    op.create_index('ix_kitchen_tickets_table_order_id', 'kitchen_tickets', ['table_order_id'])
    op.create_index('ix_kitchen_tickets_sale_id', 'kitchen_tickets', ['sale_id'])
    op.create_table(
        'kitchen_items',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('ticket_id', sa.Integer(), sa.ForeignKey('kitchen_tickets.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name_ru', sa.String(80), nullable=False),
        sa.Column('name_tj', sa.String(80), nullable=False),
        sa.Column('half', sa.Boolean(), nullable=False),
        sa.Column('qty', sa.Integer(), nullable=False),
        sa.Column('note', sa.String(120), nullable=False),
    )
    op.create_index('ix_kitchen_items_ticket_id', 'kitchen_items', ['ticket_id'])


def downgrade() -> None:
    op.drop_table('kitchen_items')
    op.drop_table('kitchen_tickets')
    op.drop_column('dishes', 'to_kitchen')
