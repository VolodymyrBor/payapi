import datetime
import uuid
from typing import Annotated

import pydantic

from payapi.core import annotations

from .enums import PaymentStatus


class PaymentCreate(pydantic.BaseModel):
    cart_id: uuid.UUID
    payment_method_id: uuid.UUID
    amount: Annotated[annotations.Price, pydantic.Field(gt=0)]
    currency: annotations.CurrencyCode
    status: PaymentStatus = PaymentStatus.PENDING
    idempotency_key: str | None = None


class PaymentUpdate(pydantic.BaseModel):
    status: PaymentStatus | None = None
    provider_payment_id: str | None = None  # Id of the charge at the provider, succeeded or declined
    failure_reason: str | None = None  # Why the provider declined the charge


class PaymentGet(PaymentCreate):
    """Payment, also sent to the client as the response of the payment endpoint"""

    id: uuid.UUID
    provider_payment_id: str | None
    failure_reason: str | None
    created_at: datetime.datetime
    updated_at: datetime.datetime


class PaymentItemCreate(pydantic.BaseModel):
    payment_id: uuid.UUID
    product_id: uuid.UUID
    quantity: pydantic.PositiveInt
    unit_price: annotations.Price


class PaymentItemGet(PaymentItemCreate):
    id: uuid.UUID


class PaymentRequest(pydantic.BaseModel):
    """Request body to start the payment for the active cart of a user"""

    user_id: uuid.UUID
    cart_id: uuid.UUID
    payment_method_id: uuid.UUID | None = None
    # A repeated key returns the payment it started instead of starting another. Over HTTP, the `Idempotency-Key` header
    idempotency_key: annotations.IdempotencyKey | None = None


class PaymentResponse(pydantic.BaseModel):
    """Answer to a `PaymentRequest`"""

    payment: PaymentGet
    is_repeated: bool = False  # The idempotency key of the request had already started the payment
