import enum
from collections.abc import Iterator

from injection import scoped
from injection.entrypoint import Entrypoint, entrypointmaker
from injection.loaders import PythonModuleLoader

from payapi.configs.app_configs import AppConfig

from .configurable import ConfigurableResourceManager, ConfigurableConnectionManager
from .connection import ResourceManager


class Scope(enum.StrEnum):
    LIFESPAN = 'lifespan'  # App lifespan scope
    REQUEST = 'request'  # Request scope


def scoped_resource_manager(scope: Scope):
    """Register `ResourceManager` as a scoped dependency factory."""

    def wrapper[T: ResourceManager](dependency_cls: type[T]) -> type[T]:

        @scoped(scope, on=dependency_cls)
        def dependency_factory() -> Iterator[T]:
            with dependency_cls() as dependency:
                yield dependency

        return dependency_cls

    return wrapper


def scoped_conf_resource_manager(scope: Scope):
    """Register `ConfigurableResourceManager` as a scoped dependency factory."""

    def wrapper[T: ConfigurableResourceManager](dependency_cls: type[T]) -> type[T]:

        @scoped(scope, on=dependency_cls)
        def dependency_factory(config: AppConfig) -> Iterator[T]:
            with dependency_cls.from_config(config) as dependency:
                yield dependency

        return dependency_cls

    return wrapper


def scoped_conf_connection_manager(scope: Scope):
    """Register `ConfigurableConnectionManager` as a scoped dependency factory."""

    def wrapper[T: ConfigurableConnectionManager](dependency_cls: type[T]) -> type[T]:

        @scoped(scope, on=dependency_cls)
        def dependency_factory(config: AppConfig) -> Iterator[T]:
            with dependency_cls.from_config(config) as dependency:
                yield dependency

        return dependency_cls

    return wrapper


@entrypointmaker
def entrypoint[**P, T](self: Entrypoint[P, T]) -> Entrypoint[P, T]:
    """Entrypoint for the application or scripts

    Loads all modules in the `payapi` package.
    """
    import payapi

    module_loader = PythonModuleLoader.endswith('')
    return (
        self.inject()
        .load_modules(module_loader, payapi)
    )
