"""Idempotency key of the payments, so a repeated request returns the payment it started

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-30 18:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0004'
down_revision: str | Sequence[str] | None = '0003'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade():
    op.add_column('payments', sa.Column('idempotency_key', sa.Text))
    # Scoped to the cart, so a key never finds the payment of another user. NULL keys don't conflict.
    op.create_index(
        'uq_payments_cart_id_idempotency_key',
        'payments',
        ['cart_id', 'idempotency_key'],
        unique=True,
    )


def downgrade():
    op.drop_index('uq_payments_cart_id_idempotency_key', table_name='payments')
    op.drop_column('payments', 'idempotency_key')
