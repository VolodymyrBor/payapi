import contextlib
from collections.abc import Generator
from typing import override

import flask
import injection

from payapi.core import logs
from payapi.core.dependency import Scope

from . import api

_logger = logs.get_logger('main')


@contextlib.contextmanager
def lifespan() -> Generator[None]:
    """Application lifespan, shared by all request threads."""
    with injection.define_scope(Scope.LIFESPAN, kind=injection.ScopeKind.SHARED, threadsafe=True):
        _logger.info('Application started')
        yield
    _logger.info('Application stopped')


@contextlib.contextmanager
def request_scope() -> Generator[None]:
    """Request scope, isolated per request thread."""
    with injection.define_scope(Scope.REQUEST, threadsafe=True):
        yield


class PayApi(flask.Flask):
    """Flask app that runs every request inside the request scope.

    The scope covers `before_request` hooks, the view, error handlers and `after_request` hooks.
    """

    @override
    def full_dispatch_request(self) -> flask.Response:
        with request_scope():
            return super().full_dispatch_request()


def create_app() -> PayApi:
    app = PayApi(__name__)
    app.register_blueprint(api.blueprint)
    api.errors.register_http_error_handler(app)
    return app
