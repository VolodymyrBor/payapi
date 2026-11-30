class AppError(Exception):
    """An error the app reports to its client, whatever the protocol: the HTTP API, a CLI, a bot.

    The message is for the client, so it never holds internal details. Raise one of the subclasses:
    each protocol answers a kind of error its own way, e.g. the HTTP API answers `NotFoundError` with 404.
    """


class InvalidRequestError(AppError):
    """The request itself is wrong, e.g. it gives two different values for the same thing"""


class NotFoundError(AppError):
    """What the request names doesn't exist, or isn't the client's"""


class ConflictError(AppError):
    """The current state forbids the request, e.g. paying for a cart that is not active anymore"""


class UnprocessableError(AppError):
    """The request is valid, but there's nothing it can be done with, e.g. paying for an empty cart"""


class ExternalServiceError(AppError):
    """A service the app depends on failed or didn't answer"""
