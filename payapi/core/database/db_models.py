import datetime
import decimal
import enum
import uuid
from typing import Annotated

import sqlalchemy
from sqlalchemy import orm

type UuidPk = Annotated[
    uuid.UUID,
    orm.mapped_column(primary_key=True, server_default=sqlalchemy.func.gen_random_uuid()),
]
type Price = Annotated[decimal.Decimal, orm.mapped_column(sqlalchemy.DECIMAL(12, 2))]
type Currency = Annotated[str, orm.mapped_column(sqlalchemy.CHAR(3))]
type CreatedAt = Annotated[datetime.datetime, orm.mapped_column(server_default=sqlalchemy.func.now())]
type UpdatedAt = Annotated[
    datetime.datetime,
    orm.mapped_column(server_default=sqlalchemy.func.now(), onupdate=sqlalchemy.func.now()),
]


class OnDelete(enum.StrEnum):
    CASCADE = 'CASCADE'  # Delete them too
    SET_NULL = 'SET NULL'  # Set their foreign key to NULL
    SET_DEFAULT = 'SET DEFAULT'  # Set their foreign key to its default
    RESTRICT = 'RESTRICT'  # Refuse the delete right away
    NO_ACTION = 'NO ACTION'  # Refuse the delete at the end of the statement (the default)


class Base(orm.DeclarativeBase):
    """Base of the ORM models"""

    type_annotation_map = {
        str: sqlalchemy.Text(),
        datetime.datetime: sqlalchemy.DateTime(timezone=True),
    }


class TextEnum[EnumT: enum.StrEnum](sqlalchemy.TypeDecorator[EnumT]):
    """Enum stored as its values in a TEXT column"""

    impl = sqlalchemy.Text
    cache_ok = True

    def __init__(self, enum_cls: type[EnumT]):
        super().__init__()
        self.enum_cls = enum_cls

    def process_bind_param(self, value: EnumT | None, dialect: sqlalchemy.Dialect) -> str | None:
        return None if value is None else self.enum_cls(value).value

    def process_result_value(self, value: str | None, dialect: sqlalchemy.Dialect) -> EnumT | None:
        return None if value is None else self.enum_cls(value)
