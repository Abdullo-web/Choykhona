"""messages: чат отдельно от уведомлений, фото в чате

Revision ID: b2d4f6a8c9e1
Revises: a7c3e91d5b20
Create Date: 2026-12-01 14:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'b2d4f6a8c9e1'
down_revision: str | None = 'a7c3e91d5b20'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('messages', sa.Column('kind', sa.String(length=10), server_default='chat', nullable=False))
    op.add_column('messages', sa.Column('photo', sa.String(length=200), nullable=True))
    op.alter_column('messages', 'text', server_default='')


def downgrade() -> None:
    op.alter_column('messages', 'text', server_default=None)
    op.drop_column('messages', 'photo')
    op.drop_column('messages', 'kind')
