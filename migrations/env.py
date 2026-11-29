"""Alembic environment: the database URL comes from `.config.yaml`, the metadata from the ORM models."""

from logging.config import fileConfig

import injection
import sqlalchemy
from alembic import context
from injection.loaders import load_packages

import payapi
from payapi.configs.app_configs import AppConfig
from payapi.core.database.db_models import Base

load_packages(payapi)

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline():
    """Print the SQL of the migrations instead of running it (`alembic upgrade head --sql`)"""
    context.configure(
        url=injection.get_instance(AppConfig).database.url,
        target_metadata=target_metadata,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    """Run the migrations on a connection passed by the caller (e.g. tests), or on the configured database"""
    connection = config.attributes.get('connection')
    if connection is None:
        engine = sqlalchemy.create_engine(injection.get_instance(AppConfig).database.url, poolclass=sqlalchemy.NullPool)
        with engine.connect() as connection:
            _run_migrations(connection)
    else:
        _run_migrations(connection)


def _run_migrations(connection: sqlalchemy.Connection):
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
