"""Gunicorn settings for production, tunable through the `gunicorn` section of `.config.yaml`.

WSGI has no lifespan events, so the worker hooks open the lifespan scope after the fork
and close it on graceful shutdown (SIGTERM).
"""

import contextlib

from payapi.configs.app_configs import AppConfig
from payapi.core.logs import logger_configure
from payapi.main import lifespan

_config = AppConfig()
_lifespan_context = contextlib.ExitStack()

# Server socket
bind = f'{_config.server.host}:{_config.server.port}'
keepalive = _config.gunicorn.keepalive
forwarded_allow_ips = ','.join(_config.gunicorn.forwarded_allow_ips)

# Worker processes
worker_class = 'gthread'
workers = _config.gunicorn.workers
threads = _config.gunicorn.threads
timeout = _config.gunicorn.timeout
graceful_timeout = _config.gunicorn.graceful_timeout
preload_app = False  # The app and its lifespan must be created in the worker, after the fork
worker_tmp_dir = '/dev/shm'  # Heartbeat file on tmpfs, so a slow container disk can't stall workers

# The app is managed by its container (signals, replicas), not by `gunicornc`. Its socket would be created
# in the home directory, which the container's user doesn't have.
control_socket_disable = True

accesslog = '-'


def post_worker_init(worker):
    logger_configure()
    _lifespan_context.enter_context(lifespan())


def worker_exit(server, worker):
    _lifespan_context.close()
