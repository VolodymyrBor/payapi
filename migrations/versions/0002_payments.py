"""Payments of the carts, and at most one active cart per user

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-29 22:25:53.303367
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0002'
down_revision: str | Sequence[str] | None = '0001'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade():
    op.create_table(
        'payments',
        sa.Column('id', sa.Uuid, primary_key=True, server_default=sa.func.gen_random_uuid()),
        sa.Column('cart_id', sa.Uuid, sa.ForeignKey('carts.id'), nullable=False),
        sa.Column('payment_method_id', sa.Uuid, sa.ForeignKey('user_payment_methods.id'), nullable=False),
        sa.Column('amount', sa.Numeric(12, 2), sa.CheckConstraint('amount > 0'), nullable=False),
        sa.Column('currency', sa.CHAR(3), nullable=False),
        sa.Column(
            'status',
            sa.Text,
            sa.CheckConstraint("status IN ('pending', 'succeeded', 'failed')"),
            nullable=False,
            server_default='pending',
        ),
        sa.Column('provider_payment_id', sa.Text),
        sa.Column('failure_reason', sa.Text),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('idx_payments_payment_method_id', 'payments', ['payment_method_id'])
    # At most one pending or succeeded payment per cart, so a cart can't be charged twice
    op.create_index(
        'uq_payments_cart_id_live',
        'payments',
        ['cart_id'],
        unique=True,
        postgresql_where=sa.text("status IN ('pending', 'succeeded')"),
    )
    # At most one active cart per user, as the base schema describes but doesn't enforce
    op.create_index(
        'uq_carts_user_id_active',
        'carts',
        ['user_id'],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )


def downgrade():
    op.drop_index('uq_carts_user_id_active', table_name='carts')
    op.drop_table('payments')  # Drops its indexes too
