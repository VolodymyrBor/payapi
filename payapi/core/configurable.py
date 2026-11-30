import abc

import pydantic

from payapi.configs.app_configs import AppConfig

from .connection import ConnectionManager, ResourceManager


class Configurable[ConfigT: pydantic.BaseModel](abc.ABC):
    """Class that can be configured using the `AppConfig`"""

    @classmethod
    @abc.abstractmethod
    def from_config[T](cls: type[T], config: AppConfig) -> T:
        """Create an instance of the class from the `AppConfig`"""

    def __init__(self, config: ConfigT, *args, **kwargs):
        self.config = config
        super().__init__(*args, **kwargs)


class ConfigurableResourceManager[ConfigT: pydantic.BaseModel](ResourceManager, Configurable[ConfigT], abc.ABC):
    """`ResourceManager` that can be configured using the `AppConfig`"""



class ConfigurableConnectionManager[
    ConfigT: pydantic.BaseModel,
    ConnectionT,
](
    ConnectionManager[ConnectionT],
    Configurable[ConfigT],
    abc.ABC,
):
    """`ConnectionManager` that can be configured using the `AppConfig`"""

