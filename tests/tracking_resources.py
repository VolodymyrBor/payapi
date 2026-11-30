"""Scoped test dependencies that record whether they are connected."""

from typing import Self, override

from payapi.configs.app_configs import AppConfig, ServerConfig
from payapi.core.configurable import ConfigurableResourceManager
from payapi.core.connection import ResourceManager
from payapi.core.dependency import Scope, scoped_conf_resource_manager, scoped_resource_manager


class TrackingResource(ResourceManager):
    def __init__(self):
        self.is_connected = False

    @override
    def connect(self):
        self.is_connected = True

    @override
    def close(self):
        self.is_connected = False


@scoped_resource_manager(Scope.LIFESPAN)
class LifespanResource(TrackingResource):
    pass


@scoped_resource_manager(Scope.REQUEST)
class RequestResource(TrackingResource):
    pass


@scoped_conf_resource_manager(Scope.REQUEST)
class ConfiguredResource(TrackingResource, ConfigurableResourceManager[ServerConfig]):
    """A resource built from the `server` section of the config"""

    def __init__(self, config: ServerConfig):
        super().__init__()
        self.config = config

    @override
    @classmethod
    def from_config(cls, config: AppConfig) -> Self:
        return cls(config.server)
