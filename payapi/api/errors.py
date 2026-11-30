import functools
import http

import flask

from payapi.core import errors, logs

_logger = logs.get_logger('api')

ERROR_STATUSES: dict[type[errors.AppError], http.HTTPStatus] = {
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
