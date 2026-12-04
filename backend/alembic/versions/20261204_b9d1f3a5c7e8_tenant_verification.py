"""tenants: подтверждение новой чайханы (фото, статус проверки)

Revision ID: b9d1f3a5c7e8
Revises: a8c0e2f4b6d7
Create Date: 2026-12-04 12:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = 'b9d1f3a5c7e8'
down_revision: str | None = 'a8c0e2f4b6d7'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Уже существующие чайханы считаются подтверждёнными (server_default approved)
    op.add_column('tenants', sa.Column('verify_status', sa.String(length=10), server_default='approved', nullable=False))
    op.add_column('tenants', sa.Column('verify_note', sa.String(length=300), server_default='', nullable=False))
    op.add_column('tenants', sa.Column('verify_comment', sa.String(length=300), server_default='', nullable=False))
    op.add_column('tenants', sa.Column('verify_photos', postgresql.ARRAY(sa.String(length=200)), server_default='{}', nullable=False))
    op.add_column('tenants', sa.Column('verify_sent_at', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    for col in ('verify_sent_at', 'verify_photos', 'verify_comment', 'verify_note', 'verify_status'):
        op.drop_column('tenants', col)
