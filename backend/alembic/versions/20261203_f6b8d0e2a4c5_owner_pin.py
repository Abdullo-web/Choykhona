"""tenants.owner_pin_hash: PIN владельца для опасных действий

Revision ID: f6b8d0e2a4c5
Revises: e5a7c9d1f3b4
Create Date: 2026-12-03 15:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'f6b8d0e2a4c5'
down_revision: str | None = 'e5a7c9d1f3b4'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('tenants', sa.Column('owner_pin_hash', sa.String(length=255), nullable=True))


def downgrade() -> None:
    op.drop_column('tenants', 'owner_pin_hash')
