"""
Multi-stage Dockerfile for the FastAPI API service.
Stage 1 (builder): install dependencies.
Stage 2 (runtime): copy only what's needed; run as non-root.
"""
# ── Builder ──────────────────────────────────────────────────────────────────
FROM python:3.12-slim AS builder

WORKDIR /build

# Install uv for fast dependency resolution
RUN pip install --no-cache-dir uv==0.4.30

COPY pyproject.toml .
# Generate a lock file and install into /build/.venv
RUN uv venv .venv && \
    uv pip install --no-cache --project . .

# ── Runtime ───────────────────────────────────────────────────────────────────
FROM python:3.12-slim AS runtime

# Create a non-root user
RUN addgroup --system appgroup && adduser --system --ingroup appgroup appuser

WORKDIR /app

# Copy the virtual environment from the builder stage
COPY --from=builder /build/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"

# Copy application code
COPY app ./app

# Switch to non-root user before starting
USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

