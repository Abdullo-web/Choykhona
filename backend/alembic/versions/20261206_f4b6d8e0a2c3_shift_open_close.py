"""shift_closes → смены кассира: открыть (сколько в кассе) и закрыть

Revision ID: f4b6d8e0a2c3
Revises: e3a5c7d9f1b2
Create Date: 2026-12-06 20:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'f4b6d8e0a2c3'
down_revision: str | None = 'e3a5c7d9f1b2'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('shift_closes', sa.Column('status', sa.String(10), server_default='closed', nullable=False))
    op.add_column('shift_closes', sa.Column('opened_by', sa.Integer(), sa.ForeignKey('users.id'), nullable=True))
    op.add_column('shift_closes', sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True))
    op.alter_column('shift_closes', 'author_id', existing_type=sa.Integer(), nullable=True)
    op.alter_column('shift_closes', 'expected', existing_type=sa.BigInteger(), nullable=True)
    op.alter_column('shift_closes', 'counted', existing_type=sa.BigInteger(), nullable=True)
    op.execute("UPDATE shift_closes SET closed_at = created_at")  # старые записи — это закрытия


def downgrade() -> None:
    op.execute("DELETE FROM shift_closes WHERE status = 'open'")
    op.alter_column('shift_closes', 'counted', existing_type=sa.BigInteger(), nullable=False)
    op.alter_column('shift_closes', 'expected', existing_type=sa.BigInteger(), nullable=False)
    op.alter_column('shift_closes', 'author_id', existing_type=sa.Integer(), nullable=False)
    op.drop_column('shift_closes', 'closed_at')
    op.drop_column('shift_closes', 'opened_by')
    op.drop_column('shift_closes', 'status')
