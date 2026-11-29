import datetime
import uuid
from typing import Annotated

import pydantic

from payapi.core import annotations

from .enums import CartStatus


class UserCreate(pydantic.BaseModel):
    email: annotations.NotEmptyStr
    name: annotations.NotEmptyStr


class UserUpdate(pydantic.BaseModel):
    email: annotations.NotEmptyStr | None = None
    name: annotations.NotEmptyStr | None = None


class UserGet(UserCreate):
    id: uuid.UUID
    created_at: datetime.datetime
    updated_at: datetime.datetime


class ProductCreate(pydantic.BaseModel):
    name: annotations.NotEmptyStr
    price: Annotated[annotations.Price, pydantic.Field(ge=0)]
    currency: annotations.CurrencyCode = 'USD'
    stock_quantity: pydantic.NonNegativeInt = 0


class ProductUpdate(pydantic.BaseModel):
    name: annotations.NotEmptyStr | None = None
    price: Annotated[annotations.Price, pydantic.Field(ge=0)] | None = None
    currency: annotations.CurrencyCode | None = None
    stock_quantity: pydantic.NonNegativeInt | None = None


class ProductGet(ProductCreate):
    id: uuid.UUID
    created_at: datetime.datetime
    updated_at: datetime.datetime


class CartCreate(pydantic.BaseModel):
    user_id: uuid.UUID
    status: CartStatus = CartStatus.ACTIVE


class CartUpdate(pydantic.BaseModel):
    status: CartStatus | None = None


class CartGet(CartCreate):
    id: uuid.UUID
    created_at: datetime.datetime
    updated_at: datetime.datetime


class CartItemCreate(pydantic.BaseModel):
    cart_id: uuid.UUID
    product_id: uuid.UUID
    quantity: pydantic.PositiveInt
    unit_price: annotations.Price  # Frozen when the product is added, so later price changes don't affect the cart


class CartItemUpdate(pydantic.BaseModel):
    quantity: pydantic.PositiveInt | None = None


class CartItemGet(CartItemCreate):
    id: uuid.UUID
    created_at: datetime.datetime


class UserPaymentMethodCreate(pydantic.BaseModel):
    user_id: uuid.UUID
    provider_token: annotations.NotEmptyStr  # Sent to the payment provider to charge the card
    last_four: annotations.CardLastFour | None = None
    is_default: bool = False


class UserPaymentMethodUpdate(pydantic.BaseModel):
    is_default: bool | None = None


class UserPaymentMethodGet(UserPaymentMethodCreate):
    id: uuid.UUID
    created_at: datetime.datetime
