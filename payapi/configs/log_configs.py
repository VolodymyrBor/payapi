import enum

import pydantic

from payapi.core import annotations


@enum.unique
class LogLevel(enum.StrEnum):
    CRITICAL = 'CRITICAL'
    ERROR = 'ERROR'
    WARNING = 'WARNING'
    INFO = 'INFO'
    DEBUG = 'DEBUG'


class LogsConfig(pydantic.BaseModel):
    level: LogLevel = LogLevel.INFO
    root_level: LogLevel = LogLevel.WARNING
    datefmt: annotations.NotEmptyStr = '%Y-%m-%d %H:%M:%S'
    fmt: annotations.NotEmptyStr = '%(asctime)s %(levelname)-7s %(name)-15s: %(message)s'
