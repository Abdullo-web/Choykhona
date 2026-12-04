"""messages: уведомления чайхана ↔ администратор; программа пока без срока

Revision ID: a7c3e91d5b20
Revises: c16303cff77a
Create Date: 2026-12-01 12:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'a7c3e91d5b20'
down_revision: str | None = 'c16303cff77a'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'messages',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('tenant_id', sa.Integer(), nullable=False),
        sa.Column('from_admin', sa.Boolean(), nullable=False),
        sa.Column('text', sa.String(length=2000), nullable=False),
        sa.Column('author_id', sa.Integer(), nullable=True),
        sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['author_id'], ['users.id']),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_messages_tenant_id'), 'messages', ['tenant_id'], unique=False)
    # Программа пока бесплатная: снимаем срок у всех чайхан, чтобы никого не закрыло
    op.execute("UPDATE tenants SET paid_until = NULL")


def downgrade() -> None:
    op.drop_index(op.f('ix_messages_tenant_id'), table_name='messages')
    op.drop_table('messages')
