"""Generic `Table` operations, through `UserTable`. Needs the migrated PostgreSQL from `docker compose up postgres`.

Nothing is committed: the request session rolls back on close, so the tests leave the database unchanged.
"""

import logging
import uuid

import injection
import pytest
import sqlalchemy

from payapi.core.database import RowNotFoundError, UniqueViolationError
from payapi.main import request_scope
from payapi.modules.shop.db_models import UserDb
from payapi.modules.shop.models import CartCreate, UserCreate, UserGet, UserUpdate
from payapi.modules.shop.tables import CartTable, UserTable

pytestmark = pytest.mark.postgres


@pytest.fixture
def user_table(app):
    with request_scope():
        yield injection.get_instance(UserTable)


@pytest.fixture
def user(user_table) -> UserGet:
    return user_table.insert(UserCreate(email=f'{uuid.uuid4()}@example.com', name='Carol'))


def test_insert_returns_the_get_model_with_server_defaults(user):
    assert isinstance(user, UserGet)
    assert user.name == 'Carol'
    assert isinstance(user.id, uuid.UUID)
    assert user.created_at is not None


def test_get_returns_the_row(user_table, user):
    assert user_table.get(user.id) == user


def test_get_raises_when_the_row_is_missing(user_table):
    assert user_table.get_or_none(uuid.uuid4()) is None
    with pytest.raises(RowNotFoundError):
        user_table.get(uuid.uuid4())


def test_find_matches_the_criteria(user_table, user):
    assert user_table.find_one(UserDb.email == user.email) == user
    assert user_table.find_many(UserDb.email == user.email) == [user]
    assert user_table.find_one_or_none(UserDb.email == 'nobody@example.com') is None


def test_find_one_raises_when_no_row_matches(user_table):
    with pytest.raises(RowNotFoundError):
        user_table.find_one(UserDb.email == 'nobody@example.com')


def test_count_matches_the_criteria(user_table, user):
    assert user_table.count(UserDb.email == user.email) == 1
    assert user_table.count(UserDb.email == 'nobody@example.com') == 0


def test_update_sets_only_the_given_fields(user_table, user):
    updated_user = user_table.update(user.id, UserUpdate(name='Caroline'))

    assert updated_user.name == 'Caroline'
    assert updated_user.email == user.email
    assert user_table.get(user.id) == updated_user


def test_update_and_delete_raise_when_the_row_is_missing(user_table):
    with pytest.raises(RowNotFoundError):
        user_table.update(uuid.uuid4(), UserUpdate(name='Nobody'))
    with pytest.raises(RowNotFoundError):
        user_table.delete(uuid.uuid4())


def test_delete_removes_the_row(user_table, user):
    user_table.delete(user.id)

    assert user_table.get_or_none(user.id) is None


def test_unique_violation_keeps_the_transaction_usable(user_table, user):
    with pytest.raises(UniqueViolationError) as error:
        user_table.insert(UserCreate(email=user.email, name='Copy'))

    assert error.value.constraint_name == 'users_email_key'
    assert user_table.get(user.id) == user


def test_other_integrity_error_is_raised_as_it_is(user_table, user):
    """A foreign key violation isn't a unique violation: it comes from SQLAlchemy, unchanged"""
    cart_table = injection.get_instance(CartTable)

    with pytest.raises(sqlalchemy.exc.IntegrityError) as error:
        cart_table.insert(CartCreate(user_id=uuid.uuid4()))

    assert not isinstance(error.value, UniqueViolationError)
    assert user_table.get(user.id) == user  # The savepoint kept the transaction usable


def test_tables_are_one_per_request(app):
    with request_scope():
        first_table = injection.get_instance(UserTable)
        assert injection.get_instance(UserTable) is first_table
    with request_scope():
        assert injection.get_instance(UserTable) is not first_table


def test_table_is_shown_with_its_model(user_table):
    assert repr(user_table) == 'UserTable[UserDb]'


def test_operations_are_logged_without_values(user_table, caplog):
    caplog.set_level(logging.DEBUG, logger='payapi')
    email = f'{uuid.uuid4()}@example.com'

    user = user_table.insert(UserCreate(email=email, name='Dave'))
    user_table.update(user.id, UserUpdate(name='David'))
    user_table.find_one(UserDb.email == email)

    assert [record.levelno for record in caplog.records] == [logging.DEBUG] * len(caplog.records)
    assert {record.name for record in caplog.records} == {'payapi.UserTable'}
    assert f'Create UserDb id {user.id}' in caplog.messages
    assert f'Get UserDb id {user.id}' in caplog.messages
    assert f'Update UserDb id {user.id}' in caplog.messages
    assert 'Find UserDb' in caplog.messages
    assert all(email not in message and 'David' not in message for message in caplog.messages)
