"""Items of the payments: a snapshot of the cart when the payment started

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-30 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0003'
down_revision: str | Sequence[str] | None = '0002'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade():
    op.create_table(
        'payment_items',
        sa.Column('id', sa.Uuid, primary_key=True, server_default=sa.func.gen_random_uuid()),
        sa.Column('payment_id', sa.Uuid, sa.ForeignKey('payments.id', ondelete='CASCADE'), nullable=False),
        sa.Column('product_id', sa.Uuid, sa.ForeignKey('products.id'), nullable=False),
        sa.Column('quantity', sa.Integer, sa.CheckConstraint('quantity > 0'), nullable=False),
        sa.Column('unit_price', sa.Numeric(12, 2), nullable=False),
    )
    op.create_index('idx_payment_items_payment_id', 'payment_items', ['payment_id'])


def downgrade():
    op.drop_table('payment_items')  # Drops its index too
