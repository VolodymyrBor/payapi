"""`PaymentController` with an idempotency key: a repeated request gets the payment it started.

Needs the migrated PostgreSQL. Parallel requests with the same key are tested in `test_payment_concurrency.py`.
"""

import uuid

from payapi.core import errors
from payapi.modules.payment_provider import mocks
from payapi.modules.payment_provider.enums import ChargeStatus
from payapi.modules.payment_provider.models import Charge, ChargeRequest
from payapi.modules.payment_provider.services import PaymentProviderError
from payapi.modules.payments.enums import PaymentStatus
from payapi.modules.shop.enums import CartStatus
from tests.payment_helpers import (
    cart_status,
    connections_in_use,
    handle,
    payment_statuses,
    rejection,
    set_cart_status,
)
from tests.shop_fixtures import UNIT_PRICE, add_cart, add_cart_item, add_payment_method


def test_repeated_key_returns_the_payment_without_charging_again(shop):
    payment = handle(shop.payment_request(idempotency_key='key-1'))

    assert handle(shop.payment_request(idempotency_key='key-1')) == payment
    assert payment.idempotency_key == 'key-1'
    assert payment_statuses(shop.cart_id) == [PaymentStatus.SUCCEEDED]


def test_repeated_key_returns_the_declined_payment_instead_of_retrying(shop):
    declined_card_id = add_payment_method(shop.user_id, 'tok_test_declined')
    request = shop.payment_request(payment_method_id=declined_card_id, idempotency_key='key-1')
    payment = handle(request)

    assert handle(request) == payment
    assert payment_statuses(shop.cart_id) == [PaymentStatus.FAILED]


def test_new_key_retries_after_a_decline(shop):
    declined_card_id = add_payment_method(shop.user_id, 'tok_test_declined')
    handle(shop.payment_request(payment_method_id=declined_card_id, idempotency_key='key-1'))

    payment = handle(shop.payment_request(idempotency_key='key-2'))

    assert payment.status == PaymentStatus.SUCCEEDED
    assert payment_statuses(shop.cart_id) == [PaymentStatus.FAILED, PaymentStatus.SUCCEEDED]


def test_repeated_key_of_a_pending_payment_charges_it_again(shop, monkeypatch):
    unavailable_card_id = add_payment_method(shop.user_id, 'tok_test_unavailable')
    rejection(shop.payment_request(payment_method_id=unavailable_card_id, idempotency_key='key-1'))
    monkeypatch.setattr(mocks, 'UNAVAILABLE_TOKEN_MARK', 'no token has it')  # The provider answers again

    payment = handle(shop.payment_request(idempotency_key='key-1'))

    assert payment.status == PaymentStatus.SUCCEEDED
    assert payment.payment_method_id == unavailable_card_id
    assert payment_statuses(shop.cart_id) == [PaymentStatus.SUCCEEDED]
    assert cart_status(shop.cart_id) == CartStatus.CHECKED_OUT


def test_repeated_key_of_a_pending_payment_checks_out_a_cart_abandoned_since(shop, monkeypatch):
    unavailable_card_id = add_payment_method(shop.user_id, 'tok_test_unavailable')
    rejection(shop.payment_request(payment_method_id=unavailable_card_id, idempotency_key='key-1'))
    set_cart_status(shop.cart_id, CartStatus.ABANDONED)
    monkeypatch.setattr(mocks, 'UNAVAILABLE_TOKEN_MARK', 'no token has it')  # The provider answers again

    payment = handle(shop.payment_request(idempotency_key='key-1'))

    assert payment.status == PaymentStatus.SUCCEEDED  # The first charge may have succeeded, so the cart is paid
    assert cart_status(shop.cart_id) == CartStatus.CHECKED_OUT


def test_no_database_connection_is_held_while_a_pending_payment_is_charged_again(shop, monkeypatch):
    unavailable_card_id = add_payment_method(shop.user_id, 'tok_test_unavailable')
    rejection(shop.payment_request(payment_method_id=unavailable_card_id, idempotency_key='key-1'))
    connections_during_charge = []

    def charge(_provider: mocks.MockPaymentProviderService, request: ChargeRequest) -> Charge:
        connections_during_charge.append(connections_in_use())
        return Charge(id=f'ch_{request.payment_id.hex}', status=ChargeStatus.SUCCEEDED)

    monkeypatch.setattr(mocks.MockPaymentProviderService, '_charge', charge)

    handle(shop.payment_request(idempotency_key='key-1'))

    assert connections_during_charge == [0]


def test_repeated_key_of_a_pending_payment_stays_pending_without_the_provider(shop):
    unavailable_card_id = add_payment_method(shop.user_id, 'tok_test_unavailable')
    rejection(shop.payment_request(payment_method_id=unavailable_card_id, idempotency_key='key-1'))

    assert rejection(shop.payment_request(idempotency_key='key-1')) is PaymentProviderError
    assert payment_statuses(shop.cart_id) == [PaymentStatus.PENDING]


def test_repeated_key_with_another_payment_method_is_unprocessable(shop):
    handle(shop.payment_request(idempotency_key='key-1'))
    other_card_id = add_payment_method(shop.user_id, 'tok_test_mastercard')

    request = shop.payment_request(payment_method_id=other_card_id, idempotency_key='key-1')

    assert rejection(request) is errors.UnprocessableError


def test_key_is_scoped_to_the_cart(shop):
    handle(shop.payment_request(idempotency_key='key-1'))  # Checks the first cart out
    next_cart_id = add_cart(shop.user_id)
    add_cart_item(next_cart_id, shop.product_id, quantity=1)

    payment = handle(shop.payment_request(cart_id=next_cart_id, idempotency_key='key-1'))

    assert payment.cart_id == next_cart_id
    assert payment.amount == UNIT_PRICE


def test_key_used_by_another_user_is_not_found(shop):
    """The cart is checked before the key, so a key never reveals another user's payment"""
    handle(shop.payment_request(idempotency_key='key-1'))

    assert rejection(shop.payment_request(user_id=uuid.uuid4(), idempotency_key='key-1')) is errors.NotFoundError
