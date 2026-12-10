"""shift_closes: убрать пустые поля «забрали» / «оставили» (от прежней версии смены)

Revision ID: a5c7e9f1b3d4
Revises: f4b6d8e0a2c3
Create Date: 2026-12-10 12:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'a5c7e9f1b3d4'
down_revision: str | None = 'f4b6d8e0a2c3'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column('shift_closes', 'left')
    op.drop_column('shift_closes', 'taken')


def downgrade() -> None:
    op.add_column('shift_closes', sa.Column('taken', sa.BigInteger(), server_default='0', nullable=False))
    op.add_column('shift_closes', sa.Column('left', sa.BigInteger(), nullable=True))
