from typing import Self, override

import injection
import sqlalchemy
from sqlalchemy import orm

from payapi.core import logs
from payapi.configs.app_configs import AppConfig
from payapi.configs.database_configs import DatabaseConfig

from .configurable import ConfigurableConnectionManager
from .dependency import Scope, scoped_conf_connection_manager


@scoped_conf_connection_manager(Scope.LIFESPAN)
class Database(ConfigurableConnectionManager[DatabaseConfig, sqlalchemy.Engine], logs.LoggerMixin):
    """Engine with the connection pool, shared by all requests"""

    logger_name = 'db'

    @override
    @classmethod
    def from_config(cls, config: AppConfig) -> Self:
        return cls(config.database)

    @property
    def engine(self) -> sqlalchemy.Engine:
        return self._connected_conn

    @override
    def connect(self):
        super().connect()
        self.logger.info('Database is connected')

    @override
    def _create_connection(self) -> sqlalchemy.Engine:
        url = sqlalchemy.URL.create(
            drivername='postgresql+psycopg',
            host=self.config.host,
            port=self.config.port,
            database=self.config.name,
            username=self.config.user,
            password=self.config.password.get_secret_value(),
        )
        return sqlalchemy.create_engine(
            url,
            echo=self.config.echo,
            pool_size=self.config.pool_size,
            max_overflow=self.config.max_overflow,
            pool_timeout=self.config.pool_timeout,
            pool_pre_ping=self.config.pool_pre_ping,
        )

    @override
    def close(self):
        self._connected_conn.dispose()
        super().close()
        self.logger.info('Database is disconnected')


@scoped_conf_connection_manager(Scope.REQUEST)
class DatabaseSession(ConfigurableConnectionManager[DatabaseConfig, orm.Session]):
    """ORM session of one request. Changes that aren't committed are rolled back on close."""

    def __init__(self, config: DatabaseConfig, db: Database):
        super().__init__(config)
        self.db = db

    @override
    @classmethod
    def from_config(cls, config: AppConfig) -> Self:
        return cls(
            config=config.database,
            db=injection.get_instance(Database),
        )

    @property
    def session(self) -> orm.Session:
        return self._connected_conn

    @override
    def _create_connection(self) -> orm.Session:
        return orm.Session(self.db.engine)

    @override
    def close(self):
        self._connected_conn.close()
        super().close()
