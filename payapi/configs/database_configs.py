import pydantic
import sqlalchemy

from payapi.core import annotations


class DatabaseConfig(pydantic.BaseModel):
    host: annotations.NotEmptyStr = 'localhost'
    port: annotations.Port = 5432
    name: annotations.NotEmptyStr = 'payapi'
    user: annotations.NotEmptyStr = 'payapi'
    password: pydantic.SecretStr = pydantic.SecretStr('payapi')

    echo: bool = False
    pool_size: pydantic.PositiveInt = 8
    max_overflow: pydantic.NonNegativeInt = 0
    pool_timeout: pydantic.PositiveInt = 30
    pool_pre_ping: bool = True

    @property
    def url(self) -> sqlalchemy.URL:
        return sqlalchemy.URL.create(
            drivername='postgresql+psycopg',
            host=self.host,
            port=self.port,
            database=self.name,
            username=self.user,
            password=self.password.get_secret_value(),
        )
