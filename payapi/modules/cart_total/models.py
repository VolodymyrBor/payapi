import uuid

import pydantic

from payapi.core import annotations


class CartTotalRequest(pydantic.BaseModel):
    """Body of the request to the cart total service"""

    cart_id: uuid.UUID


class CartTotal(pydantic.BaseModel):
    """How much to pay for a cart, as the cart total service calculates it"""

    amount: annotations.Price
    currency: annotations.CurrencyCode
