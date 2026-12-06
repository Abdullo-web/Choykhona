"""sales: скидка (взяли меньше, чем по меню) и причина; shift_closes: начало смены, забрали, оставили в кассе

Revision ID: e3a5c7d9f1b2
Revises: c1e3a5b7d9f0
Create Date: 2026-12-06 18:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'e3a5c7d9f1b2'
down_revision: str | None = 'c1e3a5b7d9f0'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('sales', sa.Column('discount', sa.BigInteger(), server_default='0', nullable=False))
    op.add_column('sales', sa.Column('discount_reason', sa.String(80), server_default='', nullable=False))
    op.add_column('shift_closes', sa.Column('opening', sa.BigInteger(), nullable=True))
    op.add_column('shift_closes', sa.Column('taken', sa.BigInteger(), server_default='0', nullable=False))
    op.add_column('shift_closes', sa.Column('left', sa.BigInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column('shift_closes', 'left')
    op.drop_column('shift_closes', 'taken')
    op.drop_column('shift_closes', 'opening')
    op.drop_column('sales', 'discount_reason')
    op.drop_column('sales', 'discount')
