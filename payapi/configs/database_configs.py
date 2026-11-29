import pydantic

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
