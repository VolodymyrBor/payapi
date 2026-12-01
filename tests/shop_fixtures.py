"""Shop data committed for tests that commit, like the payment controller and endpoint.

Each test gets its own user, cart and card from the `shop` fixture, deleted after the test.
Loaded as a plugin by `conftest.py`. A test that uses `shop` is marked `postgres` by this plugin.
"""

import dataclasses
import decimal
import uuid
from collections.abc import Iterator

import injection
import pytest
import sqlalchemy

from payapi.core.database import Database
from payapi.main import request_scope
from payapi.modules.payments.db_models import PaymentDb
from payapi.modules.payments.models import PaymentRequest
from payapi.modules.shop import db_models, models
from payapi.modules.shop.tables import CartItemTable, CartTable, ProductTable, UserPaymentMethodTable, UserTable

UNIT_PRICE = decimal.Decimal('45.00')
QUANTITY = 2  # The cart total is 90.00 USD
ALICE_PAYMENT_METHOD_ID = uuid.UUID('11111111-2222-3333-4444-555555555555')  # A card of the sample data


@dataclasses.dataclass
class Shop:
    user_id: uuid.UUID
    cart_id: uuid.UUID
    payment_method_id: uuid.UUID
    product_id: uuid.UUID

    def payment_request(self, **fields) -> PaymentRequest:
        return PaymentRequest.model_validate({'user_id': self.user_id, 'cart_id': self.cart_id, **fields})


def add_payment_method(user_id: uuid.UUID, token: str, *, is_default: bool = False) -> uuid.UUID:
    with request_scope():
        payment_method = injection.get_instance(UserPaymentMethodTable).insert(
            models.UserPaymentMethodCreate(user_id=user_id, provider_token=token, is_default=is_default),
        )
        injection.get_instance(UserPaymentMethodTable).session.commit()
    return payment_method.id


def add_cart(user_id: uuid.UUID) -> uuid.UUID:
    """A new active cart of the user, whose other carts must not be active"""
    with request_scope():
        cart = injection.get_instance(CartTable).insert(models.CartCreate(user_id=user_id))
        injection.get_instance(CartTable).session.commit()
    return cart.id


def add_cart_item(cart_id: uuid.UUID, product_id: uuid.UUID, quantity: int):
    with request_scope():
        injection.get_instance(CartItemTable).insert(
            models.CartItemCreate(cart_id=cart_id, product_id=product_id, quantity=quantity, unit_price=UNIT_PRICE),
        )
        injection.get_instance(CartItemTable).session.commit()


@pytest.hookimpl(tryfirst=True)  # Before `-m` selects the tests by their marks
def pytest_collection_modifyitems(items: list[pytest.Item]):
    """Mark the tests that use `shop` as `postgres`, since the fixture commits its rows to the database"""
    for item in items:
        if 'shop' in getattr(item, 'fixturenames', ()):
            item.add_marker(pytest.mark.postgres)


@pytest.fixture
def shop(app) -> Iterator[Shop]:
    """A user with an active cart of 2 x 45.00 USD and a default card that the mock provider charges"""
    with request_scope():
        user = injection.get_instance(UserTable).insert(
            models.UserCreate(email=f'{uuid.uuid4()}@example.com', name='Payer'),
        )
        product = injection.get_instance(ProductTable).insert(models.ProductCreate(name='Kettle', price=UNIT_PRICE))
        cart = injection.get_instance(CartTable).insert(models.CartCreate(user_id=user.id))
        injection.get_instance(CartItemTable).insert(
            models.CartItemCreate(cart_id=cart.id, product_id=product.id, quantity=QUANTITY, unit_price=UNIT_PRICE),
        )
        injection.get_instance(UserTable).session.commit()
    shop = Shop(
        user_id=user.id,
        cart_id=cart.id,
        payment_method_id=add_payment_method(user.id, 'tok_test_visa', is_default=True),
        product_id=product.id,
    )
    yield shop
    with injection.get_instance(Database).engine.begin() as connection:
        user_cart_ids = sqlalchemy.select(db_models.CartDb.id).where(db_models.CartDb.user_id == shop.user_id)
        connection.execute(sqlalchemy.delete(PaymentDb).where(PaymentDb.cart_id.in_(user_cart_ids)))
        connection.execute(sqlalchemy.delete(db_models.CartDb).where(db_models.CartDb.user_id == shop.user_id))
        payment_method_db = db_models.UserPaymentMethodDb
        connection.execute(sqlalchemy.delete(payment_method_db).where(payment_method_db.user_id == shop.user_id))
        connection.execute(sqlalchemy.delete(db_models.ProductDb).where(db_models.ProductDb.id == shop.product_id))
        connection.execute(sqlalchemy.delete(db_models.UserDb).where(db_models.UserDb.id == shop.user_id))
