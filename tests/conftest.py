import logging

import pytest
from injection.loaders import load_packages

import payapi
from payapi.core.profiles import Profile, load_profiles
from payapi.main import create_app, lifespan

# Register every dependency, then load the profiles, before the first resolution locks the injection module.
# The tests use the mocks of the external services, whatever the local config says.
load_packages(payapi)
load_profiles([Profile.MOCKED])

pytest_plugins = ['tests.shop_fixtures']


@pytest.fixture(autouse=True)
def restore_logging():
    """Undo `logger_configure()` calls, so a test can't change logging for the next ones."""
    loggers = (logging.getLogger(''), logging.getLogger('payapi'))
    states = [(logger, logger.handlers[:], logger.level) for logger in loggers]
    yield
    for logger, handlers, level in states:
        logger.handlers[:] = handlers
        logger.setLevel(level)


@pytest.fixture
def app():
    with lifespan():
        yield create_app()


@pytest.fixture
def client(app):
    return app.test_client()
