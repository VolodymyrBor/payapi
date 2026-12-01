import contextlib
import decimal
import http
import json
import logging
import subprocess
import sys
import uuid
from collections.abc import Iterator

import httpx
import injection
import pytest

from payapi.configs.app_configs import AppConfig
from payapi.configs.http_configs import EndpointConfig, RetryConfig
from payapi.configs.payment_provider_configs import PaymentProviderServiceConfig
from payapi.modules.payment_provider.enums import ChargeStatus
from payapi.modules.payment_provider.mocks import MockPaymentProviderService
from payapi.modules.payment_provider.models import Charge, ChargeRequest
from payapi.modules.payment_provider.services import (
    BasePaymentProviderService,
    PaymentProviderError,
    PaymentProviderService,
)
from tests.http_answers import AnsweringTransport

PAYMENT_ID = uuid.UUID('99999999-9999-9999-9999-999999999999')
RETRIES = 2
CHARGE_REQUEST = ChargeRequest(
    payment_id=PAYMENT_ID,
    token='tok_test_alice_visa',
    amount=decimal.Decimal('70.00'),
    currency='USD',
)
SUCCEEDED_RESPONSE = httpx.Response(200, json={'id': 'ch_1', 'status': 'succeeded'})
UNAVAILABLE_RESPONSE = httpx.Response(503)


@contextlib.contextmanager
def http_provider(*answers: httpx.Response | Exception) -> Iterator[tuple[PaymentProviderService, list[httpx.Request]]]:
    """HTTP provider whose requests get the given answers in order, and the list of requests it sent"""
    config = PaymentProviderServiceConfig(
        base_url='http://provider.test',
        charge=EndpointConfig(
            path='/charges',
            retry=RetryConfig(total=RETRIES, backoff_factor=0, allowed_methods={http.HTTPMethod.POST}),
        ),
    )
    transport = AnsweringTransport(*answers)
    with PaymentProviderService(config, transport=transport) as provider:
        yield provider, transport.sent_requests


def test_http_provider_posts_the_charge_with_an_idempotency_key():
    with http_provider(SUCCEEDED_RESPONSE) as (provider, sent_requests):
        charge = provider.charge(CHARGE_REQUEST)

    assert charge == Charge(id='ch_1', status=ChargeStatus.SUCCEEDED)
    (request,) = sent_requests
    assert request.method == 'POST'
    assert request.url == 'http://provider.test/charges'
    assert request.headers['Idempotency-Key'] == str(PAYMENT_ID)
    assert json.loads(request.content) == {'token': 'tok_test_alice_visa', 'amount': '70.00', 'currency': 'USD'}


def test_http_provider_returns_a_declined_charge():
    declined_response = httpx.Response(
        200,
        json={'id': 'ch_2', 'status': 'declined', 'failure_reason': 'insufficient_funds'},
    )
    with http_provider(declined_response) as (provider, _):
        charge = provider.charge(CHARGE_REQUEST)

    assert charge.status == ChargeStatus.DECLINED
    assert charge.failure_reason == 'insufficient_funds'


def test_http_provider_retries_with_the_same_idempotency_key():
    with http_provider(UNAVAILABLE_RESPONSE, SUCCEEDED_RESPONSE) as (provider, sent_requests):
        provider.charge(CHARGE_REQUEST)

    assert [request.headers['Idempotency-Key'] for request in sent_requests] == [str(PAYMENT_ID)] * 2


def test_http_provider_raises_once_the_retries_are_used_up():
    with http_provider(*[UNAVAILABLE_RESPONSE] * (RETRIES + 1)) as (provider, sent_requests):
        with pytest.raises(PaymentProviderError) as error:
            provider.charge(CHARGE_REQUEST)

    assert isinstance(error.value.__cause__, httpx.HTTPStatusError)
    assert len(sent_requests) == RETRIES + 1


def test_http_provider_does_not_retry_a_client_error():
    with http_provider(httpx.Response(400)) as (provider, sent_requests):
        with pytest.raises(PaymentProviderError):
            provider.charge(CHARGE_REQUEST)

    assert len(sent_requests) == 1


def test_http_provider_raises_for_an_invalid_answer():
    with http_provider(httpx.Response(200, json={'status': 'charged'})) as (provider, _):
        with pytest.raises(PaymentProviderError):
            provider.charge(CHARGE_REQUEST)


@pytest.fixture
def mock_provider(app):
    """The provider injected under the mock profile, which `conftest.py` loads"""
    return injection.get_instance(BasePaymentProviderService)


def test_mock_profile_injects_the_mock(mock_provider):
    assert isinstance(mock_provider, MockPaymentProviderService)


def test_mock_charges_a_card(mock_provider):
    charge = mock_provider.charge(CHARGE_REQUEST)

    assert charge.status == ChargeStatus.SUCCEEDED
    assert charge == mock_provider.charge(CHARGE_REQUEST)  # The same payment gives the same charge


def test_mock_declines_a_declined_token(mock_provider):
    charge = mock_provider.charge(CHARGE_REQUEST.model_copy(update={'token': 'tok_test_declined'}))

    assert charge.status == ChargeStatus.DECLINED
    assert charge.failure_reason == 'card_declined'


def test_mock_raises_for_an_unavailable_token(mock_provider):
    with pytest.raises(PaymentProviderError):
        mock_provider.charge(CHARGE_REQUEST.model_copy(update={'token': 'tok_test_unavailable'}))


def test_charge_is_logged_at_info_without_the_token(mock_provider, caplog):
    caplog.set_level(logging.INFO, logger='payapi.payment_provider')

    mock_provider.charge(CHARGE_REQUEST)

    assert [(record.levelno, record.message) for record in caplog.records] == [
        (logging.INFO, f'Charge 70.00 USD for payment id {PAYMENT_ID}: succeeded'),
    ]


def test_failure_is_logged_at_warning(mock_provider, caplog):
    caplog.set_level(logging.INFO, logger='payapi.payment_provider')

    with pytest.raises(PaymentProviderError):
        mock_provider.charge(CHARGE_REQUEST.model_copy(update={'token': 'tok_test_unavailable'}))

    assert [(record.levelno, record.message) for record in caplog.records] == [
        (logging.WARNING, f'Failed to charge payment id {PAYMENT_ID}'),
    ]


def test_http_provider_is_built_from_its_config_section(app):
    app_config = injection.get_instance(AppConfig)

    assert PaymentProviderService.from_config(app_config).config is app_config.payment_provider_service


def test_default_profile_injects_the_http_provider():
    """Runs in a new process: profiles can't be unloaded once dependencies are resolved, like in this one"""
    script = (
        'import injection, payapi;'
        'from injection.loaders import load_packages;'
        'from payapi.main import lifespan;'
        'from payapi.modules.payment_provider.services import BasePaymentProviderService;'
        'load_packages(payapi);'
        'scope = lifespan(); scope.__enter__();'
        'print(type(injection.get_instance(BasePaymentProviderService)).__name__)'
    )

    result = subprocess.run([sys.executable, '-c', script], capture_output=True, text=True, check=False)

    # The last line: the lifespan logs to stdout before it
    assert result.stdout.splitlines()[-1:] == [PaymentProviderService.__name__], result.stderr
