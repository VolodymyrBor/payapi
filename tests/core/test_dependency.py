"""Registration helpers and the profiles of the entrypoint, `core/dependency.py`"""

import contextlib
from collections.abc import Iterable, Iterator

import injection
import pytest
from injection import find_instance
from injection.exceptions import ScopeUndefinedError

from payapi.configs.app_configs import AppConfig
from payapi.core import dependency
from payapi.core.profiles import Profile
from payapi.main import request_scope
from tests.tracking_resources import ConfiguredResource


def test_configurable_resource_is_built_from_the_config_and_closed_with_its_scope(app):
    with request_scope():
        resource = find_instance(ConfiguredResource)
        assert resource.config is injection.get_instance(AppConfig).server
        assert resource.is_connected

    assert not resource.is_connected
    with pytest.raises(ScopeUndefinedError):
        find_instance(ConfiguredResource)


def test_entrypoint_functions_run_with_the_profiles_of_the_config(monkeypatch):
    """The profiles are read from a config built directly, so `AppConfig` isn't resolved before they load"""
    config = AppConfig()
    config.injection_profiles = {Profile.MOCKED}
    loaded_profiles = []

    @contextlib.contextmanager
    def record_profiles(profiles: Iterable[Profile]) -> Iterator[None]:
        loaded_profiles.append(set(profiles))
        yield

    monkeypatch.setattr(dependency, 'AppConfig', lambda: config)
    monkeypatch.setattr(dependency, 'load_profiles', record_profiles)

    assert dependency._with_configured_profiles(lambda answer: answer)(42) == 42
    assert loaded_profiles == [{Profile.MOCKED}]
