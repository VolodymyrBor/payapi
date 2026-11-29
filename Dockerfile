FROM python:3.15-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.0 /uv /usr/local/bin/uv

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY payapi ./payapi
COPY wsgi.py gunicorn.conf.py ./
COPY migrations ./migrations
COPY alembic.ini ./

EXPOSE 8000

CMD [".venv/bin/gunicorn", "wsgi:app"]
