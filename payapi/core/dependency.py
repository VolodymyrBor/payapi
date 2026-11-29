import enum
import functools
from collections.abc import Callable, Iterator, Sequence

from injection import scoped
from injection.entrypoint import Entrypoint, entrypointmaker
from injection.loaders import PythonModuleLoader

from payapi.configs.app_configs import AppConfig

from .configurable import ConfigurableResourceManager, ConfigurableConnectionManager
from .connection import ResourceManager
from .profiles import load_profiles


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


def scoped_conf_connection_manager(scope: Scope, *, on: Sequence[type] = ()):
    """Register `ConfigurableConnectionManager` as a scoped dependency factory.

    `on` adds the types it is also injected as, e.g. the interface it implements.
    """

    def wrapper[T: ConfigurableConnectionManager](dependency_cls: type[T]) -> type[T]:

        @scoped(scope, on=(dependency_cls, *on))
        def dependency_factory(config: AppConfig) -> Iterator[T]:
            with dependency_cls.from_config(config) as dependency:
                yield dependency

        return dependency_cls

    return wrapper


def _with_configured_profiles[**P, T](function: Callable[P, T]) -> Callable[P, T]:
    """Run the function with the profiles of the config loaded.

    The config is built directly: resolving the `AppConfig` singleton before the profiles are loaded
    would lock the injection module.
    """

    @functools.wraps(function)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
        with load_profiles(AppConfig().injection_profiles):
            return function(*args, **kwargs)

    return wrapper


@entrypointmaker
def entrypoint[**P, T](self: Entrypoint[P, T]) -> Entrypoint[P, T]:
    """Entrypoint for the application or scripts

    Loads all modules in the `payapi` package, then the profiles of the config, then injects the arguments.
    """
    import payapi

    module_loader = PythonModuleLoader.endswith('')
    return (
        self.inject()
        .decorate(_with_configured_profiles)
        .load_modules(module_loader, payapi)
    )
