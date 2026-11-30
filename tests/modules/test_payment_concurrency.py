"""`PaymentController` under concurrent requests: the cart is never locked, yet each cart is charged once.

Needs the migrated PostgreSQL. Each request runs in its own request scope, so with its own database session.
"""

import collections
import concurrent.futures
import threading
import uuid
from typing import override

import injection
import pytest
import sqlalchemy

from payapi.core import errors
from payapi.core.database import Database
from payapi.modules.cart_total.models import CartTotal
from payapi.modules.cart_total.services import BaseCartTotalService
from payapi.modules.payments.enums import PaymentStatus
from payapi.modules.shop import db_models
from payapi.modules.shop.enums import CartStatus
from tests.payment_helpers import handle, payment_statuses, rejection
from tests.shop_fixtures import QUANTITY, UNIT_PRICE

SHOP_TOTAL = CartTotal(amount=QUANTITY * UNIT_PRICE, currency='USD')  # The total of the `shop` cart
PARALLEL_REQUESTS = 5  # Within the connection pool, so no request waits for a connection


class CartChangingTotalService(BaseCartTotalService):
    """Answers the total of the cart before `change`, which another transaction commits meanwhile"""

    def __init__(self, change: sqlalchemy.Executable):
        self.change = change

    @override
    def _get_total(self, cart_id: uuid.UUID) -> CartTotal:
        with injection.get_instance(Database).engine.begin() as connection:
            connection.execute(self.change)
        return SHOP_TOTAL


@pytest.mark.parametrize(
    'change_cart',
    [
        lambda shop: sqlalchemy.insert(db_models.CartItemDb).values(
            cart_id=shop.cart_id,
            product_id=shop.product_id,
            quantity=1,
            unit_price=UNIT_PRICE,
        ),
        lambda shop: sqlalchemy.update(db_models.CartItemDb)
        .where(db_models.CartItemDb.cart_id == shop.cart_id)
        .values(quantity=QUANTITY + 1),
        lambda shop: sqlalchemy.delete(db_models.CartItemDb).where(db_models.CartItemDb.cart_id == shop.cart_id),
        lambda shop: sqlalchemy.update(db_models.CartDb)
        .where(db_models.CartDb.id == shop.cart_id)
        .values(status=CartStatus.ABANDONED),
    ],
    ids=['item added', 'quantity changed', 'items removed', 'cart abandoned'],
)
def test_cart_changed_while_the_total_is_calculated_is_a_conflict(shop, change_cart):
    total_service = CartChangingTotalService(change_cart(shop))

    assert rejection(shop.payment_request(), total_service) is errors.ConflictError
    assert payment_statuses(shop.cart_id) == []


class RestoredCartTotalService(BaseCartTotalService):
    """Answers the total of other items: the cart changed and changed back while the total was calculated"""

    @override
    def _get_total(self, cart_id: uuid.UUID) -> CartTotal:
        return CartTotal(amount=UNIT_PRICE, currency='USD')


def test_total_of_other_items_than_the_cart_has_is_a_conflict(shop):
    assert rejection(shop.payment_request(), RestoredCartTotalService()) is errors.ConflictError
    assert payment_statuses(shop.cart_id) == []


class BarrierCartTotalService(BaseCartTotalService):
    """Answers the total once every parallel request asked for it, so they all insert their payment at once"""

    def __init__(self, barrier: threading.Barrier):
        self.barrier = barrier

    @override
    def _get_total(self, cart_id: uuid.UUID) -> CartTotal:
        self.barrier.wait(timeout=10)
        return SHOP_TOTAL


@pytest.mark.parametrize('idempotency_key', [None, 'key-1'], ids=['without key', 'with the same key'])
def test_parallel_requests_charge_the_cart_once(shop, idempotency_key):
    total_service = BarrierCartTotalService(threading.Barrier(PARALLEL_REQUESTS))

    def pay() -> PaymentStatus | type[errors.AppError]:
        try:
            return handle(shop.payment_request(idempotency_key=idempotency_key), total_service).status
        except errors.AppError as error:
            return type(error)

    with concurrent.futures.ThreadPoolExecutor(PARALLEL_REQUESTS) as executor:
        outcomes = [future.result() for future in [executor.submit(pay) for _ in range(PARALLEL_REQUESTS)]]

    assert collections.Counter(outcomes) == {PaymentStatus.SUCCEEDED: 1, errors.ConflictError: PARALLEL_REQUESTS - 1}
    assert payment_statuses(shop.cart_id) == [PaymentStatus.SUCCEEDED]
