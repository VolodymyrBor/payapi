import uuid
from typing import Annotated

import pydantic

from payapi.core import annotations

from .enums import ChargeStatus


class ChargeRequest(pydantic.BaseModel):
    """A charge of a card. All fields but `payment_id` are the body of the request to the provider."""

    payment_id: uuid.UUID  # Sent as the `Idempotency-Key`, so a retried charge isn't charged twice
    token: annotations.NotEmptyStr  # The provider token of the card, never logged
    amount: Annotated[annotations.Price, pydantic.Field(gt=0)]
    currency: annotations.CurrencyCode


class Charge(pydantic.BaseModel):
    """The answer of the provider to a charge"""

    id: annotations.NotEmptyStr  # Id of the charge at the provider, saved as `provider_payment_id`
    status: ChargeStatus
    failure_reason: str | None = None  # Why the provider declined the charge
