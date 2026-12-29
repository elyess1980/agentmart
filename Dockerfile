# ---------- Stage 1: Builder ----------
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Copy uv binary from the official image to install locked dependencies
COPY --from=ghcr.io/astral-sh/uv:0.14 /uv /uvx /bin/

# Install dependencies first for better Docker layer caching
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-cache --no-dev


# ---------- Stage 2: Runtime ----------
FROM python:3.12-slim AS runtime

# Override APP_HOST (defaults to 127.0.0.1) so the container accepts external traffic
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH" \
    APP_HOST=0.0.0.0 \
    APP_PORT=8000

WORKDIR /app

# Copy only the prebuilt virtualenv and application source (uv is not needed at runtime)
COPY --from=builder /app/.venv /app/.venv
COPY . .

# Keep application code read-only; make only the SQLite database directory writable
RUN chmod -R go-w /app \
    && mkdir -p /app/database \
    && chown -R 1000:1000 /app/database

# Run as a non-root user with a real home directory
RUN useradd --create-home --uid 1000 --shell /usr/sbin/nologin appuser
USER 1000:1000

EXPOSE 8000

# Verify API readiness using Python stdlib (no curl needed in the image)
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3)"]

CMD ["python", "-m", "api"]
