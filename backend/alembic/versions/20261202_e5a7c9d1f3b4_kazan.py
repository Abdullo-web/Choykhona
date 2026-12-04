"""kazan: повар закладывает казан, продукты списываются сразу, продажи блюда их не списывают

Revision ID: e5a7c9d1f3b4
Revises: d4f6b8c0e2a3
Create Date: 2026-12-02 14:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'e5a7c9d1f3b4'
down_revision: str | None = 'd4f6b8c0e2a3'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'kazan_batches',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('tenant_id', sa.Integer(), nullable=False),
        sa.Column('dish_id', sa.Integer(), nullable=False),
        sa.Column('date', sa.Date(), nullable=False),
        sa.Column('author_id', sa.Integer(), nullable=False),
        sa.Column('portions', sa.Integer(), nullable=False),
        sa.Column('cost', sa.BigInteger(), nullable=False),
        sa.Column('comment', sa.String(length=200), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.ForeignKeyConstraint(['dish_id'], ['dishes.id']),
        sa.ForeignKeyConstraint(['author_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_kazan_batches_tenant_id', 'kazan_batches', ['tenant_id'])
    op.create_index('ix_kazan_batches_dish_id', 'kazan_batches', ['dish_id'])
    op.create_table(
        'kazan_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('kazan_id', sa.Integer(), nullable=False),
        sa.Column('product_id', sa.Integer(), nullable=False),
        sa.Column('qty', sa.Numeric(14, 3), nullable=False),
        sa.ForeignKeyConstraint(['kazan_id'], ['kazan_batches.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['product_id'], ['products.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_kazan_items_kazan_id', 'kazan_items', ['kazan_id'])
    op.add_column('stock_moves', sa.Column('kazan_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_stock_moves_kazan', 'stock_moves', 'kazan_batches', ['kazan_id'], ['id'])
    op.create_index('ix_stock_moves_kazan_id', 'stock_moves', ['kazan_id'])
    op.add_column('dishes', sa.Column('cook_writeoff', sa.Boolean(), server_default='false', nullable=False))


def downgrade() -> None:
    op.drop_column('dishes', 'cook_writeoff')
    op.drop_index('ix_stock_moves_kazan_id', table_name='stock_moves')
    op.drop_constraint('fk_stock_moves_kazan', 'stock_moves', type_='foreignkey')
    op.drop_column('stock_moves', 'kazan_id')
    op.drop_index('ix_kazan_items_kazan_id', table_name='kazan_items')
    op.drop_table('kazan_items')
    op.drop_index('ix_kazan_batches_dish_id', table_name='kazan_batches')
    op.drop_index('ix_kazan_batches_tenant_id', table_name='kazan_batches')
    op.drop_table('kazan_batches')
