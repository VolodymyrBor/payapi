import logging

import alembic.command
import alembic.config
import injection
import pytest
import sqlalchemy
from injection.loaders import load_packages

import payapi
from payapi.configs.app_configs import ROOT_DIR, AppConfig
from payapi.core.profiles import Profile, load_profiles
from payapi.main import create_app, lifespan

# Register every dependency, then load the profiles, before the first resolution locks the injection module.
# The tests use the mocks of the external services, whatever the local config says.
load_packages(payapi)
load_profiles([Profile.MOCKED])

pytest_plugins = ['tests.shop_fixtures']

TEST_DATABASE_SUFFIX = '_test'


@pytest.fixture(scope='session')
def test_database():
    """Run the `postgres` tests on their own database, e.g. `payapi_test`, so they never touch the data of the app.

    It is created again and migrated for each test session that runs such a test, on the PostgreSQL server
    of `.config.yaml`.
    """
    database_config = injection.get_instance(AppConfig).database
    server = sqlalchemy.create_engine(database_config.url, isolation_level='AUTOCOMMIT', poolclass=sqlalchemy.NullPool)
    database_config.name += TEST_DATABASE_SUFFIX  # What the app and the migrations connect to from now on
    with server.connect() as connection:
        connection.execute(sqlalchemy.text(f'DROP DATABASE IF EXISTS "{database_config.name}" WITH (FORCE)'))
        connection.execute(sqlalchemy.text(f'CREATE DATABASE "{database_config.name}"'))
    alembic.command.upgrade(alembic.config.Config(toml_file=ROOT_DIR / 'pyproject.toml'), 'head')


def refuse_database_connection(_engine: sqlalchemy.Engine):
    msg = 'This test connects to the database: mark it with `@pytest.mark.postgres`'
    raise AssertionError(msg)


@pytest.fixture(autouse=True)
def database_of_postgres_tests(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch):
    """Give the test database to the tests marked `postgres`, and no database at all to the other ones.

    So `pytest -m "not postgres"` runs without a PostgreSQL server, and a test missing the mark fails
    instead of connecting to the database of the app.
    """
    if request.node.get_closest_marker('postgres'):
        request.getfixturevalue('test_database')
    else:
        monkeypatch.setattr(sqlalchemy.Engine, 'connect', refuse_database_connection)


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
