import runpy
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from injection import find_instance
from injection.exceptions import ScopeUndefinedError

from payapi.configs import app_configs
from tests.tracking_resources import LifespanResource

GUNICORN_CONF_PATH = Path(__file__).parents[1] / 'gunicorn.conf.py'


@pytest.fixture
def gunicorn_conf():
    return runpy.run_path(str(GUNICORN_CONF_PATH))


def test_settings_are_read_from_app_config(monkeypatch):
    app_config = app_configs.AppConfig()
    app_config.server.port = 9000
    app_config.gunicorn.workers = 3
    monkeypatch.setattr(app_configs, 'AppConfig', lambda: app_config)

    gunicorn_conf = runpy.run_path(str(GUNICORN_CONF_PATH))

    assert gunicorn_conf['bind'] == '0.0.0.0:9000'
    assert gunicorn_conf['workers'] == 3


def test_worker_hooks_open_and_close_lifespan(gunicorn_conf):
    worker = MagicMock()

    gunicorn_conf['post_worker_init'](worker)
    resource = find_instance(LifespanResource)
    assert resource.is_connected

    gunicorn_conf['worker_exit'](MagicMock(), worker)
    assert not resource.is_connected
    with pytest.raises(ScopeUndefinedError):
        find_instance(LifespanResource)


def test_loading_settings_does_not_lock_injection():
    """Gunicorn loads its settings before `wsgi.py` registers the dependencies, so they must not resolve any."""
    script = f'import runpy; runpy.run_path({str(GUNICORN_CONF_PATH)!r}); import wsgi'

    result = subprocess.run([sys.executable, '-c', script], capture_output=True, text=True, check=False)

    assert result.returncode == 0, result.stderr
