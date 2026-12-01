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
from payapi.configs.cart_total_configs import CartTotalServiceConfig
from payapi.configs.http_configs import EndpointConfig, RetryConfig
from payapi.main import request_scope
from payapi.modules.cart_total.mocks import MockCartTotalService
from payapi.modules.cart_total.models import CartTotal
from payapi.modules.cart_total.services import BaseCartTotalService, CartTotalError, CartTotalService
from tests.http_answers import AnsweringTransport

CART_ID = uuid.UUID('c1c1c1c1-c1c1-c1c1-c1c1-c1c1c1c1c1c1')  # The sample cart: 1 x 45.00 and 2 x 12.50 USD
CART_TOTAL = CartTotal(amount=decimal.Decimal('70.00'), currency='USD')
RETRIES = 2
TOTAL_RESPONSE = httpx.Response(200, json={'amount': '70.00', 'currency': 'USD'})
UNAVAILABLE_RESPONSE = httpx.Response(503)


@contextlib.contextmanager
def http_service(*answers: httpx.Response | Exception) -> Iterator[tuple[CartTotalService, list[httpx.Request]]]:
    """HTTP service whose requests get the given answers in order, and the list of requests it sent"""
    config = CartTotalServiceConfig(
        base_url='http://cart-total.test',
        cart_total=EndpointConfig(
            path='/carts/total',
            retry=RetryConfig(total=RETRIES, backoff_factor=0, allowed_methods={http.HTTPMethod.POST}),
        ),
    )
    transport = AnsweringTransport(*answers)
    with CartTotalService(config, transport=transport) as service:
        yield service, transport.sent_requests


def test_http_service_posts_the_cart_and_returns_its_total():
    with http_service(TOTAL_RESPONSE) as (service, sent_requests):
        assert service.get_total(CART_ID) == CART_TOTAL

    (request,) = sent_requests
    assert request.method == 'POST'
    assert request.url == 'http://cart-total.test/carts/total'
    assert json.loads(request.content) == {'cart_id': str(CART_ID)}


def test_http_service_retries_a_retryable_status():
    with http_service(UNAVAILABLE_RESPONSE, TOTAL_RESPONSE) as (service, sent_requests):
        service.get_total(CART_ID)

    assert len(sent_requests) == 2


def test_http_service_retries_a_network_error():
    with http_service(httpx.ConnectError('Connection refused'), TOTAL_RESPONSE) as (service, sent_requests):
        service.get_total(CART_ID)

    assert len(sent_requests) == 2


def test_http_service_raises_once_the_retries_are_used_up():
    with http_service(*[UNAVAILABLE_RESPONSE] * (RETRIES + 1)) as (service, sent_requests):
        with pytest.raises(CartTotalError) as error:
            service.get_total(CART_ID)

    assert isinstance(error.value.__cause__, httpx.HTTPStatusError)
    assert len(sent_requests) == RETRIES + 1


def test_http_service_does_not_retry_a_client_error():
    with http_service(httpx.Response(404)) as (service, sent_requests):
        with pytest.raises(CartTotalError):
            service.get_total(CART_ID)

    assert len(sent_requests) == 1


def test_http_service_raises_for_an_invalid_answer():
    with http_service(httpx.Response(200, json={'amount': 'seventy'})) as (service, _):
        with pytest.raises(CartTotalError):
            service.get_total(CART_ID)


@pytest.fixture
def mock_service(app):
    """The service injected under the mock profile, which `conftest.py` loads"""
    with request_scope():
        yield injection.get_instance(BaseCartTotalService)


def test_mock_profile_injects_the_mock(mock_service):
    assert isinstance(mock_service, MockCartTotalService)


@pytest.mark.postgres
def test_mock_sums_the_cart_items(mock_service):
    assert mock_service.get_total(CART_ID) == CART_TOTAL


@pytest.mark.postgres
def test_mock_raises_for_a_cart_without_items(mock_service):
    with pytest.raises(CartTotalError):
        mock_service.get_total(uuid.uuid4())


def test_http_service_is_built_from_its_config_section(app):
    app_config = injection.get_instance(AppConfig)

    assert CartTotalService.from_config(app_config).config is app_config.cart_total_service


def test_default_profile_injects_the_http_service():
    """Runs in a new process: profiles can't be unloaded once dependencies are resolved, like in this one"""
    script = (
        'import injection, payapi;'
        'from injection.loaders import load_packages;'
        'from payapi.main import lifespan;'
        'from payapi.modules.cart_total.services import BaseCartTotalService;'
        'load_packages(payapi);'
        'scope = lifespan(); scope.__enter__();'
        'print(type(injection.get_instance(BaseCartTotalService)).__name__)'
    )

    result = subprocess.run([sys.executable, '-c', script], capture_output=True, text=True, check=False)

    # The last line: the lifespan logs to stdout before it
    assert result.stdout.splitlines()[-1:] == [CartTotalService.__name__], result.stderr


def test_calculated_total_is_logged_at_info(caplog):
    caplog.set_level(logging.INFO, logger='payapi.cart_total')
    with http_service(TOTAL_RESPONSE) as (service, _):
        service.get_total(CART_ID)

    assert [(record.levelno, record.message) for record in caplog.records] == [
        (logging.INFO, f'Calculated total amount 70.00 USD for cart id {CART_ID}'),
    ]


def test_failure_is_logged_at_warning(caplog):
    caplog.set_level(logging.INFO, logger='payapi.cart_total')
    with http_service(httpx.Response(404)) as (service, _):
        with pytest.raises(CartTotalError):
            service.get_total(CART_ID)

    assert [(record.levelno, record.message) for record in caplog.records] == [
        (logging.WARNING, f'Failed to calculate total amount for cart id {CART_ID}'),
    ]
