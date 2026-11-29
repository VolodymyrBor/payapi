"""WSGI entry point for production servers, e.g. `gunicorn wsgi:app`.

The lifespan scope is managed by the server hooks in `gunicorn.conf.py`.
"""

from injection.loaders import load_packages

import payapi
from payapi.main import create_app

# Register every dependency before the first resolution locks the injection module.
load_packages(payapi)

app = create_app()
