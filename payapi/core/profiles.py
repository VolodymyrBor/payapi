"""Injection profiles: the registrations of a loaded profile take precedence over the default ones.

A service has its real implementation in the default module, and its mock in a profile module,
e.g. `@injection.mod(Profile.MOCKED).scoped(...)`.
"""

import enum
from collections.abc import Iterable

from injection.loaders import LoadedProfile, ProfileLoader


class Profile(enum.StrEnum):
    MOCKED = 'mocked'  # External services (cart total, payment provider) are replaced by their mocks in the app


_SELECTED_PROFILE = 'selected'  # Combines the profiles to load, so that several are loaded at once


def load_profiles(profiles: Iterable[Profile]) -> LoadedProfile:
    """Load the given profiles, once per process.

    Call it after the modules are imported (so the profile registrations exist) and before any dependency
    is resolved: once a singleton is created, loading a profile raises `ModuleLockError`.
    """
    return ProfileLoader({_SELECTED_PROFILE: list(profiles)}).load(_SELECTED_PROFILE)
