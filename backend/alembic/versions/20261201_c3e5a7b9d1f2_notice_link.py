"""messages.link: кнопка-ссылка в уведомлении (реклама, новость)

Revision ID: c3e5a7b9d1f2
Revises: b2d4f6a8c9e1
Create Date: 2026-12-01 15:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'c3e5a7b9d1f2'
down_revision: str | None = 'b2d4f6a8c9e1'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('messages', sa.Column('link', sa.String(length=500), server_default='', nullable=False))


def downgrade() -> None:
    op.drop_column('messages', 'link')
