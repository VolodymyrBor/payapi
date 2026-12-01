"""`POST /api/payments`. The flow itself is covered by `test_payment_controller.py`, this checks the HTTP layer."""

import uuid

from tests.shop_fixtures import add_payment_method


def payment_body(shop, **fields) -> dict[str, str]:
    return {'user_id': str(shop.user_id), 'cart_id': str(shop.cart_id), **fields}


def test_charged_payment_is_created(client, shop):
    response = client.post('/api/payments', json=payment_body(shop))

    assert response.status_code == 201
    assert response.json['status'] == 'succeeded'
    assert response.json['cart_id'] == str(shop.cart_id)
    assert response.json['payment_method_id'] == str(shop.payment_method_id)
    assert response.json['amount'] == '90.00'
    assert response.json['currency'] == 'USD'
    assert response.json['failure_reason'] is None


def test_declined_payment_requires_another_payment(client, shop):
    declined_card_id = add_payment_method(shop.user_id, 'tok_test_declined')

    response = client.post('/api/payments', json=payment_body(shop, payment_method_id=str(declined_card_id)))

    assert response.status_code == 402
    assert response.json['status'] == 'failed'
    assert response.json['failure_reason'] == 'card_declined'


def test_app_error_is_answered_with_its_status_and_detail(client, shop):
    response = client.post('/api/payments', json=payment_body(shop, cart_id=str(uuid.uuid4())))

    assert response.status_code == 404
    assert response.json == {'detail': 'The cart is not found'}


def test_second_payment_of_a_cart_is_a_conflict(client, shop):
    client.post('/api/payments', json=payment_body(shop))

    response = client.post('/api/payments', json=payment_body(shop))

    assert response.status_code == 409


def test_unavailable_provider_is_a_bad_gateway(client, shop):
    unavailable_card_id = add_payment_method(shop.user_id, 'tok_test_unavailable')

    response = client.post('/api/payments', json=payment_body(shop, payment_method_id=str(unavailable_card_id)))

    assert response.status_code == 502
    assert response.json == {'detail': 'The payment provider is unavailable'}


def test_request_repeated_with_the_idempotency_key_gets_the_same_payment_as_ok(client, shop):
    headers = {'Idempotency-Key': 'key-1'}
    first_response = client.post('/api/payments', json=payment_body(shop), headers=headers)

    response = client.post('/api/payments', json=payment_body(shop), headers=headers)

    assert first_response.status_code == 201
    assert response.status_code == 200
    assert response.json == first_response.json
    assert response.json['idempotency_key'] == 'key-1'


def test_request_repeated_with_the_idempotency_key_of_a_declined_payment_still_requires_a_payment(client, shop):
    declined_card_id = add_payment_method(shop.user_id, 'tok_test_declined')
    body = payment_body(shop, payment_method_id=str(declined_card_id))
    headers = {'Idempotency-Key': 'key-1'}
    first_response = client.post('/api/payments', json=body, headers=headers)

    response = client.post('/api/payments', json=body, headers=headers)

    assert response.status_code == first_response.status_code == 402
    assert response.json == first_response.json


def test_idempotency_key_can_be_in_both_the_header_and_the_body(client, shop):
    body = payment_body(shop, idempotency_key='key-1')

    response = client.post('/api/payments', json=body, headers={'Idempotency-Key': 'key-1'})

    assert response.status_code == 201
    assert response.json['idempotency_key'] == 'key-1'


def test_different_idempotency_keys_in_the_header_and_the_body_are_a_bad_request(client, shop):
    body = payment_body(shop, idempotency_key='body-key')

    response = client.post('/api/payments', json=body, headers={'Idempotency-Key': 'header-key'})

    assert response.status_code == 400
    assert response.json == {'detail': 'The Idempotency-Key header and `idempotency_key` of the body are different'}


def test_idempotency_key_of_the_body_is_used_without_the_header(client, shop):
    response = client.post('/api/payments', json=payment_body(shop, idempotency_key='body-key'))

    assert response.json['idempotency_key'] == 'body-key'


def test_empty_idempotency_key_header_is_no_key(client, shop):
    response = client.post('/api/payments', json=payment_body(shop), headers={'Idempotency-Key': ''})

    assert response.status_code == 201
    assert response.json['idempotency_key'] is None


def test_too_long_idempotency_key_header_is_a_bad_request(client, shop):
    response = client.post('/api/payments', json=payment_body(shop), headers={'Idempotency-Key': 'k' * 256})

    assert response.status_code == 400
    assert response.json == {'detail': 'The Idempotency-Key header is longer than 255 characters'}


def test_too_long_idempotency_key_of_the_body_is_a_bad_request(client, shop):
    response = client.post('/api/payments', json=payment_body(shop, idempotency_key='k' * 256))

    assert response.status_code == 400
    assert [error['loc'] for error in response.json['validation_error']['body_params']] == [['idempotency_key']]


def test_body_that_is_not_json_is_answered_as_json(client):
    response = client.post('/api/payments', data='user_id=1', content_type='text/plain')

    assert response.status_code == 415
    assert set(response.get_json()) == {'detail'}


def test_wrong_method_is_answered_as_json(client):
    response = client.get('/api/payments')

    assert response.status_code == 405
    assert set(response.get_json()) == {'detail'}


def test_unknown_path_is_answered_as_json(client):
    response = client.get('/api/unknown')

    assert response.status_code == 404
    assert set(response.get_json()) == {'detail'}


def test_invalid_body_is_a_bad_request(client):
    response = client.post('/api/payments', json={'user_id': 'not-a-uuid'})

    assert response.status_code == 400
    invalid_fields = {error['loc'][0] for error in response.json['validation_error']['body_params']}
    assert invalid_fields == {'user_id', 'cart_id'}
