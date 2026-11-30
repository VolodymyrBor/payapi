"""The context managers of `core/connection.py`, the base of every scoped resource"""

from typing import override

import pytest

from payapi.core.connection import Closable, Connectable, ConnectionManager


class TrackingClosable(Closable):
    def __init__(self):
        self.is_closed = False

    @override
    def close(self):
        self.is_closed = True


class TrackingConnectable(Connectable):
    def __init__(self):
        self.is_connected = False

    @override
    def connect(self):
        self.is_connected = True


class ObjectConnectionManager(ConnectionManager[object]):
    @override
    def _create_connection(self) -> object:
        return object()


def test_closable_is_closed_when_its_context_exits():
    closable = TrackingClosable()

    with closable as entered:
        assert entered is closable
        assert not closable.is_closed

    assert closable.is_closed


def test_connectable_is_connected_when_its_context_enters_and_left_as_is_after():
    connectable = TrackingConnectable()

    with connectable as entered:
        assert entered is connectable
        assert connectable.is_connected

    assert connectable.is_connected


def test_connection_manager_holds_its_connection_while_connected():
    with ObjectConnectionManager() as manager:
        assert manager._connected_conn is manager._connected_conn

    with pytest.raises(ConnectionError, match='not created'):
        _ = manager._connected_conn


def test_connection_manager_connects_once():
    with ObjectConnectionManager() as manager, pytest.raises(ConnectionError, match='already created'):
        manager.connect()
