"""Base schema of the shop, from `quick-start-sql-schema.sql` (with its sample data)

Revision ID: 0001
Revises:
Create Date: 2026-11-29 22:25:52.315425
"""

import pathlib
from collections.abc import Sequence

from alembic import op

revision: str = '0001'
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


BASE_SCHEMA_PATH = pathlib.Path(__file__).parent / 'quick-start-sql-schema.sql'


def upgrade():
    op.execute(BASE_SCHEMA_PATH.read_text(encoding='utf-8'))


def downgrade():
    # In reverse order of the foreign keys. The `pgcrypto` extension is kept: other schemas may use it.
    for table in ('user_payment_methods', 'cart_items', 'carts', 'products', 'users'):
        op.drop_table(table)
