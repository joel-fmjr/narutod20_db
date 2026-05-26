# Builder stage
FROM python:3.13-slim AS builder

WORKDIR /app

# Install uv (pinned version for reproducible builds)
COPY --from=ghcr.io/astral-sh/uv:0.11.15 /uv /usr/local/bin/uv

# Copy dependency files
COPY pyproject.toml uv.lock ./

# Install production dependencies only
RUN uv sync --frozen --no-dev

# Runtime stage
FROM python:3.13-slim

WORKDIR /app

# Python runtime settings:
#   PYTHONUNBUFFERED=1  → stdout/stderr not buffered (logs appear immediately)
#   PYTHONDONTWRITEBYTECODE=1 → no .pyc files in container filesystem
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"

# Copy virtual environment from builder
COPY --from=builder /app/.venv /app/.venv

# Copy application code
COPY . .

# Create non-root user and set ownership
RUN useradd -m -u 1000 django && \
    mkdir -p /app/staticfiles /app/mediafiles && \
    chown -R django:django /app

# Switch to non-root user
USER django

EXPOSE 8000

# Default command (overridden by docker-compose via docker-entrypoint.sh)
CMD ["gunicorn", "naruto_techniques.wsgi:application", "--config", "/app/gunicorn.conf.py"]
