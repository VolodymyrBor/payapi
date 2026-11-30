import contextlib
import uuid
from collections.abc import Generator
from typing import override

import psycopg.errors
import pydantic
import sqlalchemy
import sqlalchemy.exc
from sqlalchemy import orm

from payapi.core import logs

from .db_connections import DatabaseSession
from .db_exceptions import RowNotFoundError, UniqueViolationError
from .db_models import Base


class Table[
    DbModelT: Base,
    GetModelT: pydantic.BaseModel,
    CreateModelT: pydantic.BaseModel,
    UpdateModelT: pydantic.BaseModel,
](logs.LoggerMixin):
    """CRUD operations of one ORM model, on the session of the current request.

    Takes `CreateModelT` / `UpdateModelT` and returns `GetModelT`, so the ORM rows never leave the table.
    Subclass it per model, set `db_model_cls` and `get_model_cls`,
    and register it with `@injection.scoped(Scope.REQUEST)`.
    Writes are flushed, not committed: the view commits the transaction of the request.
    Operations are logged at DEBUG under `payapi.<TableName>`, with ids and field names but never values.
    """

    db_model_cls: type[DbModelT] = NotImplemented
    get_model_cls: type[GetModelT] = NotImplemented

    def __init__(self, db_session: DatabaseSession):
        self.session: orm.Session = db_session.session

    def get_or_none(self, row_id: uuid.UUID) -> GetModelT | None:
        row = self._get_row_or_none(row_id)
        return None if row is None else self._to_get_model(row)

    def get(self, row_id: uuid.UUID) -> GetModelT:
        return self._to_get_model(self._get_row(row_id))

    def find_one_or_none(self, *criteria: sqlalchemy.ColumnElement[bool]) -> GetModelT | None:
        """The row matching all criteria, e.g. `table.find_one_or_none(CartDb.user_id == user_id)`"""
        row = self.session.scalars(self._select(*criteria)).one_or_none()
        self.logger.debug('Find %s', self._model_name)
        return None if row is None else self._to_get_model(row)

    def find_one(self, *criteria: sqlalchemy.ColumnElement[bool]) -> GetModelT:
        model = self.find_one_or_none(*criteria)
        if model is None:
            raise RowNotFoundError(self.db_model_cls)
        return model

    def find_many(self, *criteria: sqlalchemy.ColumnElement[bool]) -> list[GetModelT]:
        rows = self.session.scalars(self._select(*criteria)).all()
        self.logger.debug('Find %s: %d found', self._model_name, len(rows))
        return [self._to_get_model(row) for row in rows]

    def count(self, *criteria: sqlalchemy.ColumnElement[bool]) -> int:
        """The number of rows matching all criteria, counted by the database without loading them"""
        statement = sqlalchemy.select(sqlalchemy.func.count()).select_from(self.db_model_cls).where(*criteria)
        row_count = self.session.scalar(statement) or 0
        self.logger.debug('Count %s: %d', self._model_name, row_count)
        return row_count

    def insert(self, create_model: CreateModelT) -> GetModelT:
        """Insert a row. The returned model has its server defaults, e.g. `id` and `created_at`."""
        row = self.db_model_cls(**create_model.model_dump())
        with self._writing():
            self.session.add(row)
        model = self._to_get_model(row)
        row_id = ', '.join(map(str, sqlalchemy.inspect(row).identity or ()))
        self.logger.debug('Create %s id %s', self._model_name, row_id)
        return model

    def update(self, row_id: uuid.UUID, update_model: UpdateModelT) -> GetModelT:
        """Set the fields given in `update_model` (even to None), and leave the fields it leaves out"""
        row = self._get_row(row_id)
        values = update_model.model_dump(exclude_unset=True)
        with self._writing():
            for name, value in values.items():
                setattr(row, name, value)
        self.logger.debug('Update %s id %s', self._model_name, row_id)
        return self._to_get_model(row)

    def delete(self, row_id: uuid.UUID):
        row = self._get_row(row_id)
        with self._writing():
            self.session.delete(row)
        self.logger.debug('Delete %s id %s', self._model_name, row_id)

    def _get_row_or_none(self, row_id: uuid.UUID) -> DbModelT | None:
        row = self.session.get(self.db_model_cls, row_id)
        self.logger.debug('Get %s id %s', self._model_name, row_id)
        return row

    def _get_row(self, row_id: uuid.UUID) -> DbModelT:
        row = self._get_row_or_none(row_id)
        if row is None:
            raise RowNotFoundError(self.db_model_cls)
        return row

    def _select(self, *criteria: sqlalchemy.ColumnElement[bool]) -> sqlalchemy.Select[DbModelT]:
        return sqlalchemy.select(self.db_model_cls).where(*criteria)

    @property
    def _model_name(self) -> str:
        """Name of the model in the logs, e.g. `Payment` for `PaymentDb`"""
        return self.db_model_cls.__name__

    def _to_get_model(self, row: DbModelT) -> GetModelT:
        return self.get_model_cls.model_validate(row, from_attributes=True)

    @contextlib.contextmanager
    def _writing(self) -> Generator[None]:
        """Flush the changes in a savepoint, so a failed write leaves the rest of the transaction usable"""
        try:
            with self.session.begin_nested():
                yield
        except sqlalchemy.exc.IntegrityError as error:
            if isinstance(error.orig, psycopg.errors.UniqueViolation):
                self.logger.debug('%s violates unique constraint %s', self._model_name, error.orig.diag.constraint_name)
                raise UniqueViolationError(self.db_model_cls, error.orig.diag.constraint_name) from error
            raise

    @override
    def __repr__(self):
        return f'{self.__class__.__name__}[{self.db_model_cls.__name__}]'
