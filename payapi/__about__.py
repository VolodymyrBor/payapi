import tomllib
from typing import TypedDict

from payapi.configs import ROOT_DIR


class ProjectInfo(TypedDict):
    name: str
    version: str


def _get_project_info() -> ProjectInfo:
    pyproject = tomllib.loads((ROOT_DIR / 'pyproject.toml').read_text())
    project_section = pyproject['project']
    return ProjectInfo(
        name=project_section['name'],
        version=project_section['version'],
    )


PROJECT_INFO = _get_project_info()


__title__ = PROJECT_INFO['name']
__summary__ = ''
__uri__ = ""

__version__ = PROJECT_INFO['version']

__author__ = ''
__email__ = ''

__license__ = 'No info'
__copyright__ = f'Copyright 2026 {__author__}'
