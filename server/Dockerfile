# FloorWars API image (plan 7.3): builder with uv, minimal non-root runtime.
# Build from the repo root: docker build -t floorwars-api:local server

ARG PYTHON_IMAGE=python:3.13-slim

# Pinned uv binary; keep in step with setup-uv `version` in .github/workflows/server.yml.
FROM ghcr.io/astral-sh/uv:0.13.10 AS uv

FROM ${PYTHON_IMAGE} AS builder
COPY --from=uv /uv /usr/local/bin/uv
# Build the venv at the same path it runs from, so script shebangs stay valid.
# Use the image's system Python (identical in both stages), never a downloaded one.
# Precompile bytecode so the runtime never writes .pyc (read-only root filesystem).
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PYTHON_PREFERENCE=only-system \
    UV_PROJECT_ENVIRONMENT=/app/.venv
WORKDIR /app
# Dependencies first: this layer is reused until pyproject.toml or uv.lock changes.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project
COPY . .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-editable

FROM ${PYTHON_IMAGE} AS runtime
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app
# Trivy gate (plan 7.6): take the Debian security fixes that are newer than the base image, and
# drop pip. pip (and the msgpack, urllib3 and setuptools code vendored inside it) is the only
# thing in the system site-packages; the app runs from /app/.venv and never installs at runtime.
RUN apt-get update     && apt-get -y upgrade     && rm -rf /var/lib/apt/lists/*     && rm -rf /usr/local/lib/python3.13/site-packages/pip* /usr/local/bin/pip /usr/local/bin/pip3*
WORKDIR /app
# Root-owned and not writable by the app user; nothing at runtime writes to the filesystem.
COPY --from=builder /app /app
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
