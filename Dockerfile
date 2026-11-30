# syntax=docker/dockerfile:1

FROM python:3.15-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.13.0 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Only the dependency files are bound, so this layer is rebuilt when they change, not when the code does
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --frozen --no-dev --no-install-project


FROM python:3.15-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"

RUN groupadd --system --gid 1000 payapi \
    && useradd --system --uid 1000 --gid payapi --no-create-home payapi

WORKDIR /app

COPY --from=builder /app/.venv ./.venv
COPY pyproject.toml alembic.ini wsgi.py gunicorn.conf.py ./
COPY migrations ./migrations
COPY payapi ./payapi

USER payapi

EXPOSE 8000

CMD ["gunicorn", "wsgi:app"]
