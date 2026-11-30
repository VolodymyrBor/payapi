import functools
import http

import flask
from werkzeug.exceptions import HTTPException

from payapi.core import errors, logs

_logger = logs.get_logger('api')

ERROR_STATUSES: dict[type[errors.AppError], http.HTTPStatus] = {
    errors.InvalidRequestError: http.HTTPStatus.BAD_REQUEST,
    errors.NotFoundError: http.HTTPStatus.NOT_FOUND,
    errors.ConflictError: http.HTTPStatus.CONFLICT,
    errors.UnprocessableError: http.HTTPStatus.UNPROCESSABLE_ENTITY,
    errors.ExternalServiceError: http.HTTPStatus.BAD_GATEWAY,
}


def register_error_handlers(blueprint: flask.Blueprint):
    """Answer the app's errors raised in the views of `blueprint` with their status and `{"detail": message}`"""
    for error_cls, status in ERROR_STATUSES.items():
        blueprint.register_error_handler(error_cls, functools.partial(_error_response, status=status))


def _error_response(error: errors.AppError, *, status: http.HTTPStatus) -> tuple[dict[str, str], http.HTTPStatus]:
    _logger.warning('Reject %s %s: %d %s', flask.request.method, flask.request.path, status, error)
    return {'detail': str(error)}, status


def register_http_error_handler(app: flask.Flask):
    """Answer the errors of Flask itself as `{"detail": message}` too: an unknown path, a wrong method, a bug (500)"""
    app.register_error_handler(HTTPException, _http_error_response)


def _http_error_response(error: HTTPException) -> tuple[dict[str, str | None], int]:
    # Flask handles only the errors that have a code, the default is for the type checker
    return {'detail': error.description}, error.code or http.HTTPStatus.INTERNAL_SERVER_ERROR
