import logging
import sys
import functools

import injection

from payapi.configs.app_configs import AppConfig

_BASE_NAME = 'payapi'


def logger_configure():
    """Configure application logging: app loggers write to stdout in one format.

    Call it at startup, after all modules are loaded: resolving `AppConfig` locks the injection module.
    """
    app_config: AppConfig = injection.get_instance(AppConfig)

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(app_config.logs.fmt, app_config.logs.datefmt))

    app_logger = logging.getLogger(_BASE_NAME)
    app_logger.setLevel(app_config.logs.level)
    app_logger.handlers = [handler]  # Replaces the handler of an earlier call

    root_logger = logging.getLogger('')
    root_logger.setLevel(app_config.logs.root_level)


def get_logger(name: str) -> logging.Logger:
    """Get an app logger, a child of the base app logger.

    :param name: The name of the logger
    """
    return logging.getLogger(f'{_BASE_NAME}.{name}')


class LoggerMixin:
    logger_name: str | None = None

    @functools.cached_property
    def logger(self) -> logging.Logger:
        return get_logger(self._get_logger_name())

    def _get_logger_name(self) -> str:
        return self.logger_name or type(self).__name__
