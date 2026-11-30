"""`PaymentController` through the whole flow, with the mocks of the `mocked` profile that `conftest.py` loads.

Needs the migrated PostgreSQL. The controller commits, so the tests use the `shop` fixture of `shop_fixtures.py`.
Concurrency and idempotency have their own modules.
"""

import uuid
from typing import override

import injection
import pytest

from payapi.core import errors
from payapi.core.database import UniqueViolationError
from payapi.main import request_scope
from payapi.modules.cart_total.models import CartTotal
from payapi.modules.cart_total.services import BaseCartTotalService, CartTotalError
from payapi.modules.payment_provider.services import PaymentProviderError
from payapi.modules.payments.controllers import PaymentController
from payapi.modules.payments.db_models import PaymentDb
from payapi.modules.payments.enums import PaymentStatus
from payapi.modules.payments.models import PaymentCreate
from payapi.modules.shop import models
from payapi.modules.shop.enums import CartStatus
from payapi.modules.shop.tables import UserPaymentMethodTable
from tests.payment_helpers import (
    cart_status,
    connections_in_use,
    handle,
    payment_item_lines,
    payment_statuses,
    rejection,
    set_cart_status,
)
from tests.shop_fixtures import (
    ALICE_PAYMENT_METHOD_ID,
    QUANTITY,
    UNIT_PRICE,
    add_cart,
    add_cart_item,
    add_payment_method,
)


def test_successful_charge_checks_the_cart_out(shop):
    payment = handle(shop.payment_request())

    assert payment.status == PaymentStatus.SUCCEEDED
    assert payment.amount == QUANTITY * UNIT_PRICE
    assert payment.currency == 'USD'
    assert payment.payment_method_id == shop.payment_method_id
    assert payment.provider_payment_id == f'mock_ch_{payment.id.hex}'
    assert payment.failure_reason is None
    assert cart_status(shop.cart_id) == CartStatus.CHECKED_OUT
    assert payment_statuses(shop.cart_id) == [PaymentStatus.SUCCEEDED]


def test_payment_keeps_a_snapshot_of_the_cart_items(shop):
    payment = handle(shop.payment_request())

    assert payment_item_lines(payment.id) == [(shop.product_id, QUANTITY, UNIT_PRICE)]


def test_cart_with_a_product_on_two_lines_is_paid(shop):
    """The snapshot is compared line by line, so equal lines aren't taken for a change of the cart"""
    add_cart_item(shop.cart_id, shop.product_id, QUANTITY)

    payment = handle(shop.payment_request())

    assert payment.amount == 2 * QUANTITY * UNIT_PRICE
    assert payment_item_lines(payment.id) == [(shop.product_id, QUANTITY, UNIT_PRICE)] * 2


def test_declined_charge_fails_the_payment_and_keeps_the_cart_active(shop):
    declined_card_id = add_payment_method(shop.user_id, 'tok_test_declined')

    payment = handle(shop.payment_request(payment_method_id=declined_card_id))

    assert payment.status == PaymentStatus.FAILED
    assert payment.failure_reason == 'card_declined'
    assert cart_status(shop.cart_id) == CartStatus.ACTIVE


def test_cart_can_be_paid_with_another_card_after_a_decline(shop):
    declined_card_id = add_payment_method(shop.user_id, 'tok_test_declined')
    handle(shop.payment_request(payment_method_id=declined_card_id))

    payment = handle(shop.payment_request())

    assert payment.status == PaymentStatus.SUCCEEDED
    assert payment_statuses(shop.cart_id) == [PaymentStatus.FAILED, PaymentStatus.SUCCEEDED]


def test_unavailable_provider_leaves_the_payment_pending(shop):
    unavailable_card_id = add_payment_method(shop.user_id, 'tok_test_unavailable')

    assert rejection(shop.payment_request(payment_method_id=unavailable_card_id)) is PaymentProviderError
    assert payment_statuses(shop.cart_id) == [PaymentStatus.PENDING]
    assert cart_status(shop.cart_id) == CartStatus.ACTIVE


def test_pending_payment_blocks_a_second_one(shop):
    unavailable_card_id = add_payment_method(shop.user_id, 'tok_test_unavailable')
    rejection(shop.payment_request(payment_method_id=unavailable_card_id))

    assert rejection(shop.payment_request()) is errors.ConflictError
    assert payment_statuses(shop.cart_id) == [PaymentStatus.PENDING]


def test_paid_cart_is_not_paid_again(shop):
    handle(shop.payment_request())

    assert rejection(shop.payment_request()) is errors.ConflictError
    assert payment_statuses(shop.cart_id) == [PaymentStatus.SUCCEEDED]


def test_cart_of_another_user_is_not_found(shop):
    assert rejection(shop.payment_request(user_id=uuid.uuid4())) is errors.NotFoundError


def test_unknown_cart_is_not_found(shop):
    assert rejection(shop.payment_request(cart_id=uuid.uuid4())) is errors.NotFoundError


@pytest.mark.parametrize('status', [CartStatus.ABANDONED, CartStatus.CHECKED_OUT])
def test_inactive_cart_is_a_conflict(shop, status):
    set_cart_status(shop.cart_id, status)

    assert rejection(shop.payment_request()) is errors.ConflictError
    assert payment_statuses(shop.cart_id) == []


def test_empty_cart_is_unprocessable(shop):
    set_cart_status(shop.cart_id, CartStatus.ABANDONED)  # One active cart per user
    empty_cart_id = add_cart(shop.user_id)

    assert rejection(shop.payment_request(cart_id=empty_cart_id)) is errors.UnprocessableError


def test_card_of_another_user_is_not_found(shop):
    assert rejection(shop.payment_request(payment_method_id=ALICE_PAYMENT_METHOD_ID)) is errors.NotFoundError


def test_unknown_card_is_not_found(shop):
    assert rejection(shop.payment_request(payment_method_id=uuid.uuid4())) is errors.NotFoundError


def test_user_without_a_default_card_is_unprocessable(shop):
    with request_scope():
        injection.get_instance(UserPaymentMethodTable).update(
            shop.payment_method_id,
            models.UserPaymentMethodUpdate(is_default=False),
        )
        injection.get_instance(UserPaymentMethodTable).session.commit()

    assert rejection(shop.payment_request()) is errors.UnprocessableError


class UnavailableCartTotalService(BaseCartTotalService):
    @override
    def _get_total(self, cart_id: uuid.UUID) -> CartTotal:
        raise CartTotalError(cart_id, 'the service is down')


def test_unavailable_total_records_no_payment(shop):
    assert rejection(shop.payment_request(), UnavailableCartTotalService()) is CartTotalError
    assert payment_statuses(shop.cart_id) == []


class FreeCartTotalService(BaseCartTotalService):
    @override
    def _get_total(self, cart_id: uuid.UUID) -> CartTotal:
        return CartTotal(amount=0, currency='USD')


def test_total_that_is_not_positive_is_unprocessable(shop):
    assert rejection(shop.payment_request(), FreeCartTotalService()) is errors.UnprocessableError
    assert payment_statuses(shop.cart_id) == []


class ConnectionCountingTotalService(BaseCartTotalService):
    """Records how many database connections are in use while the total is calculated"""

    connections_in_use: int | None = None

    @override
    def _get_total(self, cart_id: uuid.UUID) -> CartTotal:
        self.connections_in_use = connections_in_use()
        return CartTotal(amount=QUANTITY * UNIT_PRICE, currency='USD')


def test_no_database_connection_is_held_while_the_total_is_calculated(shop):
    total_service = ConnectionCountingTotalService()

    handle(shop.payment_request(), total_service)

    assert total_service.connections_in_use == 0


class CartUpdateError(Exception):
    pass


def test_failed_cart_update_rolls_the_payment_result_back(shop, monkeypatch):
    """The payment and the cart are saved in one transaction, so a succeeded payment is never saved alone"""
    statuses_before_failure = []
    with request_scope():
        controller = injection.get_instance(PaymentController)

        def fail_cart_update(cart_id: uuid.UUID, cart_update: models.CartUpdate):
            payments = controller.payment_table.find_many(PaymentDb.cart_id == cart_id)
            statuses_before_failure.extend(payment.status for payment in payments)
            raise CartUpdateError

        monkeypatch.setattr(controller.cart_table, 'update', fail_cart_update)
        with pytest.raises(CartUpdateError):
            controller.response(shop.payment_request())

    assert statuses_before_failure == [PaymentStatus.SUCCEEDED]  # Written in the transaction before the failure
    assert payment_statuses(shop.cart_id) == [PaymentStatus.PENDING]
    assert cart_status(shop.cart_id) == CartStatus.ACTIVE


def test_unexpected_unique_violation_is_raised_as_it_is(shop, monkeypatch):
    """Only the payment constraints get a message for the client, any other one stays a plain conflict"""
    unexpected_violation = UniqueViolationError(PaymentDb, 'payments_pkey')
    with request_scope():
        controller = injection.get_instance(PaymentController)

        def fail_insert(payment: PaymentCreate):
            raise unexpected_violation

        monkeypatch.setattr(controller.payment_table, 'insert', fail_insert)
        with pytest.raises(UniqueViolationError) as error:
            controller.response(shop.payment_request())

    assert error.value is unexpected_violation
