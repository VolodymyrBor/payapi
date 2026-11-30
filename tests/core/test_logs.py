import logging

import injection
import pytest

from payapi.configs.app_configs import AppConfig
from payapi.configs.log_configs import LogLevel
from payapi.core.logs import LoggerMixin, get_logger, logger_configure


@pytest.fixture
def logs_config(monkeypatch):
    """The `logs` section of the injected `AppConfig`, editable per test."""
    logs = injection.get_instance(AppConfig).logs
    monkeypatch.setattr(logs, 'fmt', '%(levelname)s %(name)s: %(message)s')
    return logs


def test_app_logs_are_written_to_stdout_under_base_name(logs_config, capsys):
    logger_configure()

    get_logger('test').info('hello')

    assert capsys.readouterr().out == 'INFO payapi.test: hello\n'


def test_app_logs_below_level_are_dropped(logs_config, monkeypatch, capsys):
    monkeypatch.setattr(logs_config, 'level', LogLevel.WARNING)
    logger_configure()

    get_logger('test').info('hello')

    assert capsys.readouterr().out == ''


def test_root_level_is_set_and_app_level_is_separate(logs_config):
    logger_configure()

    assert logging.getLogger('').level == logging.WARNING
    assert logging.getLogger('payapi').level == logging.INFO


def test_logger_mixin_names_logger_after_class():
    class Service(LoggerMixin):
        pass

    assert Service().logger.name == 'payapi.Service'


def test_logger_mixin_uses_logger_name_when_set():
    class Service(LoggerMixin):
        logger_name = 'custom'

    assert Service().logger.name == 'payapi.custom'
