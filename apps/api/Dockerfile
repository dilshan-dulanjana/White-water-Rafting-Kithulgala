# Multi-stage Dockerfile for the FastAPI API service.
# Stage 1 (builder): install dependencies into /build/.venv.
# Stage 2 (runtime): copy only the venv + app code; run as non-root.

FROM python:3.12-slim AS builder

WORKDIR /app

RUN pip install --no-cache-dir uv==0.4.30

COPY pyproject.toml .
RUN uv venv /app/.venv && \
    uv pip install --no-cache -r pyproject.toml

FROM python:3.12-slim AS runtime

RUN addgroup --system appgroup && adduser --system --ingroup appgroup appuser

WORKDIR /app

COPY --from=builder /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"

COPY app ./app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/healthz').status==200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
