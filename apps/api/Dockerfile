# syntax=docker/dockerfile:1
# Stages:  deps -> runtime (default, shipped)   deps -> test (CI only, never shipped)

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS deps
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
# --frozen: install exactly what uv.lock says, fail if it is out of date.
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev

FROM deps AS test
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen
ENV PATH="/app/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
COPY app ./app
CMD ["pytest"]

FROM python:3.15-slim-bookworm AS runtime
RUN addgroup --system --gid 10001 app \
 && adduser --system --uid 10001 --ingroup app --no-create-home app \
 && mkdir -p /data/uploads && chown -R app:app /data
WORKDIR /app
COPY --from=deps /app/.venv /app/.venv
COPY app ./app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 MEDIA_LOCAL_DIR=/data/uploads
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4)"]
# FORWARDED_ALLOW_IPS (env, read by uvicorn) decides whose X-Forwarded-For we trust.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--no-server-header", "--no-access-log"]
