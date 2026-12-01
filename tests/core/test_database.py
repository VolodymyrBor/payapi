"""Database resources. Needs the PostgreSQL from `docker compose up postgres`."""

import logging

import pytest
import sqlalchemy
from injection import find_instance

from payapi.core.database import Database, DatabaseSession
from payapi.main import create_app, lifespan


@pytest.fixture
def sessions_client(app):
    """Client of a test app whose view runs a query and records the session of each request."""
    sessions = []
    test_app = create_app()

    @test_app.get('/')
    def view():
        session = find_instance(DatabaseSession).session
        sessions.append(session)
        return str(session.scalar(sqlalchemy.text('SELECT 1')))

    return test_app.test_client(), sessions


@pytest.mark.postgres
def test_session_queries_the_database(sessions_client):
    client, _ = sessions_client

    response = client.get('/')

    assert response.text == '1'


def test_session_uses_lifespan_engine(sessions_client):
    client, sessions = sessions_client

    client.get('/')

    (session,) = sessions
    assert session.get_bind() is find_instance(Database).engine


def test_each_request_gets_a_new_session_that_is_closed_after_it(sessions_client):
    client, sessions = sessions_client

    client.get('/')
    client.get('/')

    first_session, second_session = sessions
    assert first_session is not second_session
    assert not first_session.in_transaction()
    assert not second_session.in_transaction()


def test_engine_is_closed_with_lifespan():
    with lifespan():
        database_engine = find_instance(Database)

    with pytest.raises(ConnectionError):
        _ = database_engine.engine


def test_engine_logs_connect_and_disconnect(caplog):
    with caplog.at_level(logging.INFO, logger='payapi.db'), lifespan():
        find_instance(Database)

    assert [record.message for record in caplog.records if record.name == 'payapi.db'] == [
        'Database is connected',
        'Database is disconnected',
    ]
