# Builder stage
FROM python:3.13-slim AS builder

WORKDIR /app

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Copy dependency files
COPY pyproject.toml uv.lock ./

# Install dependencies
RUN uv sync --frozen --no-dev

# Runtime stage
FROM python:3.13-slim

WORKDIR /app

# Copy virtual environment from builder
COPY --from=builder /app/.venv /app/.venv

# Copy application code
COPY . .

# Create non-root user
RUN useradd -m -u 1000 django && \
    mkdir -p /app/staticfiles /app/mediafiles && \
    chown -R django:django /app

# Switch to non-root user
USER django

# Add virtualenv to PATH
ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8000

# Default command (overridden by docker-compose)
CMD ["gunicorn", "naruto_techniques.wsgi:application", "--bind", "0.0.0.0:8000"]
