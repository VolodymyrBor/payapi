"""WSGI entry point for production servers, e.g. `gunicorn wsgi:app`.

The lifespan scope is managed by the server hooks in `gunicorn.conf.py`.
"""

from injection.loaders import load_packages

import payapi
from payapi.configs.app_configs import AppConfig
from payapi.core.profiles import load_profiles
from payapi.main import create_app

load_packages(payapi)
load_profiles(AppConfig().injection_profiles)

app = create_app()
