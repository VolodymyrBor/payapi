import datetime
import decimal
import enum
import uuid

import pydantic
import sqlalchemy
from sqlalchemy import orm

from payapi.core.database.db_models import Base, CreatedAt, Currency, Price, TextEnum, UpdatedAt, UuidPk


class PaymentStatus(enum.StrEnum):
    PENDING = 'pending'  # Created, the provider hasn't answered yet
    SUCCEEDED = 'succeeded'  # The provider charged the card
    FAILED = 'failed'  # The provider declined the charge


class PaymentDb(Base):
    __tablename__ = 'payments'

    id: orm.Mapped[UuidPk]
    cart_id: orm.Mapped[uuid.UUID] = orm.mapped_column(sqlalchemy.ForeignKey('carts.id'))
    payment_method_id: orm.Mapped[uuid.UUID] = orm.mapped_column(sqlalchemy.ForeignKey('user_payment_methods.id'))
    amount: orm.Mapped[Price]
    currency: orm.Mapped[Currency]
    status: orm.Mapped[PaymentStatus] = orm.mapped_column(TextEnum(PaymentStatus), default=PaymentStatus.PENDING)
    provider_payment_id: orm.Mapped[str | None]  # Id of the charge at the provider, set when it succeeds
    failure_reason: orm.Mapped[str | None]  # Why the provider declined the charge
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


class PaymentRequest(pydantic.BaseModel):
    """Request body to start the payment for the active cart of a user"""

    user_id: uuid.UUID
    cart_id: uuid.UUID
    payment_method_id: uuid.UUID | None = None


class Payment(pydantic.BaseModel):
    """Payment sent to the client"""

    model_config = pydantic.ConfigDict(from_attributes=True)

    id: uuid.UUID
    cart_id: uuid.UUID
    payment_method_id: uuid.UUID
    amount: decimal.Decimal
    currency: str
    status: PaymentStatus
    failure_reason: str | None
    created_at: datetime.datetime
