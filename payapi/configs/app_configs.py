import logging
from pathlib import Path
from typing import override

import injection
import pydantic
import pydantic_settings

from payapi.core import annotations

from . import database_configs, gunicorn_configs, log_configs

_logger = logging.getLogger(__name__)

CONFIGS_DIR = Path(__file__).parent
APP_DIR = CONFIGS_DIR.parent
ROOT_DIR = APP_DIR.parent
CONFIG_PATH = ROOT_DIR / '.config.yaml'


class ServerConfig(pydantic.BaseModel):
    env: str = 'local'
    project_name: annotations.NotEmptyStr = 'PayApi'

    debug: bool = False
    allowed_hosts: list[str] = ['*']

    host: str = '0.0.0.0'
    port: annotations.Port = 8000


@injection.singleton
class AppConfig(pydantic_settings.BaseSettings):
    model_config = pydantic_settings.SettingsConfigDict(yaml_file=CONFIG_PATH)

    server: ServerConfig = ServerConfig()
    logs: log_configs.LogsConfig = log_configs.LogsConfig()
    gunicorn: gunicorn_configs.GunicornConfig = gunicorn_configs.GunicornConfig()
    database: database_configs.DatabaseConfig = database_configs.DatabaseConfig()

    @override
    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[pydantic_settings.BaseSettings],
        init_settings: pydantic_settings.PydanticBaseSettingsSource,
        env_settings: pydantic_settings.PydanticBaseSettingsSource,
        dotenv_settings: pydantic_settings.PydanticBaseSettingsSource,
        file_secret_settings: pydantic_settings.PydanticBaseSettingsSource,
    ) -> tuple[pydantic_settings.PydanticBaseSettingsSource, ...]:
        return (
            pydantic_settings.YamlConfigSettingsSource(settings_cls),
        )
