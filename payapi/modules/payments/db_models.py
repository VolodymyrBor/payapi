import uuid

import sqlalchemy
from sqlalchemy import orm

from payapi.core.database.db_models import Base, CreatedAt, Currency, OnDelete, Price, TextEnum, UpdatedAt, UuidPk

from .enums import PaymentStatus


class PaymentDb(Base):
    __tablename__ = 'payments'

    id: orm.Mapped[UuidPk]
    cart_id: orm.Mapped[uuid.UUID] = orm.mapped_column(sqlalchemy.ForeignKey('carts.id'))
    payment_method_id: orm.Mapped[uuid.UUID] = orm.mapped_column(sqlalchemy.ForeignKey('user_payment_methods.id'))
    amount: orm.Mapped[Price]
    currency: orm.Mapped[Currency]
    status: orm.Mapped[PaymentStatus] = orm.mapped_column(TextEnum(PaymentStatus), default=PaymentStatus.PENDING)
    provider_payment_id: orm.Mapped[str | None]  # Id of the charge at the provider, succeeded or declined
    failure_reason: orm.Mapped[str | None]  # Why the provider declined the charge
    idempotency_key: orm.Mapped[str | None]  # Given by the client, so a repeated request returns this payment
    created_at: orm.Mapped[CreatedAt]
    updated_at: orm.Mapped[UpdatedAt]


sqlalchemy.Index('idx_payments_payment_method_id', PaymentDb.payment_method_id)
# At most one pending or succeeded payment per cart, so a cart can't be charged twice
sqlalchemy.Index(
    'uq_payments_cart_id_live',
    PaymentDb.cart_id,
    unique=True,
    postgresql_where=PaymentDb.status.in_([PaymentStatus.PENDING, PaymentStatus.SUCCEEDED]),
)
# An idempotency key starts at most one payment of a cart. Scoped to the cart, so a key never finds another user's
sqlalchemy.Index('uq_payments_cart_id_idempotency_key', PaymentDb.cart_id, PaymentDb.idempotency_key, unique=True)


class PaymentItemDb(Base):
    """A cart item as it was when the payment started: what the payment pays for, whatever happens to the cart"""

    __tablename__ = 'payment_items'

    id: orm.Mapped[UuidPk]
    payment_id: orm.Mapped[uuid.UUID] = orm.mapped_column(
        sqlalchemy.ForeignKey('payments.id', ondelete=OnDelete.CASCADE),
    )
    product_id: orm.Mapped[uuid.UUID] = orm.mapped_column(sqlalchemy.ForeignKey('products.id'))
    quantity: orm.Mapped[int]
    unit_price: orm.Mapped[Price]


sqlalchemy.Index('idx_payment_items_payment_id', PaymentItemDb.payment_id)
