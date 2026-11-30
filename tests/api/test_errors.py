"""How the HTTP API answers the app's errors (`payapi/api/errors.py`), whichever layer raises them"""

import logging
import uuid

import flask
import pytest
from werkzeug.test import TestResponse

from payapi.api import errors as api_errors
from payapi.core import errors
from payapi.core.database import RowNotFoundError, UniqueViolationError
from payapi.modules.cart_total.services import CartTotalError
from payapi.modules.shop.db_models import UserDb


def answer_to(app: flask.Flask, error: Exception) -> TestResponse:
    """The answer to a view of a blueprint with the API's error handlers, which raises `error`"""
    blueprint = flask.Blueprint('raising', __name__)
    api_errors.register_error_handlers(blueprint)

    @blueprint.get('/raise')
    def raise_error():
        raise error

    app.register_blueprint(blueprint)
    return app.test_client().get('/raise')


@pytest.mark.parametrize(
    ('error', 'status'),
    [
        (errors.InvalidRequestError('The Idempotency-Key header is longer than 255 characters'), 400),
        (errors.NotFoundError('The cart is not found'), 404),
        (errors.ConflictError('The cart is checked_out, not active'), 409),
        (errors.UnprocessableError('The cart has no items'), 422),
        (errors.ExternalServiceError('The payment provider is unavailable'), 502),
    ],
)
def test_each_kind_of_error_is_answered_with_its_status_and_message(app, error, status):
    response = answer_to(app, error)

    assert response.status_code == status
    assert response.json == {'detail': str(error)}


@pytest.mark.parametrize(
    ('error', 'status'),
    [
        (RowNotFoundError(UserDb), 404),
        (UniqueViolationError(UserDb, 'users_email_key'), 409),
        (CartTotalError(uuid.uuid4(), 'connection refused'), 502),
    ],
)
def test_errors_of_tables_and_services_are_answered_as_their_kind(app, error, status):
    assert answer_to(app, error).status_code == status


def test_internal_details_of_a_service_error_are_not_answered(app):
    response = answer_to(app, CartTotalError(uuid.uuid4(), 'connection refused'))

    assert response.json == {'detail': 'The total of the cart is unavailable'}


def test_error_of_no_kind_is_an_internal_error(app):
    response = answer_to(app, errors.AppError('A bug'))

    assert response.status_code == 500
    assert set(response.get_json()) == {'detail'}
    assert 'A bug' not in response.get_json()['detail']


def test_rejected_request_is_logged_at_warning(app, caplog):
    caplog.set_level(logging.WARNING, logger='payapi.api')

    answer_to(app, errors.ConflictError('The cart is checked_out, not active'))

    assert [(record.levelno, record.message) for record in caplog.records] == [
        (logging.WARNING, 'Reject GET /raise: 409 The cart is checked_out, not active'),
    ]
