# syntax=docker/dockerfile:1

# ==============================================================================
# Stage 1: Builder — install dependencies into an isolated virtualenv with BuildKit cache
# ==============================================================================
FROM python:3.11-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /build
COPY requirements.txt .

# Use BuildKit cache mount for pip to speed up rebuilds when requirements.txt changes
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --upgrade pip && \
    pip install -r requirements.txt

# ==============================================================================
# Stage 2: Runtime — slim image containing only Python runtime, Tesseract, and app code
# ==============================================================================
FROM python:3.11-slim AS runtime

# Customize Tesseract language packs at build time if additional languages are needed:
#   docker build --build-arg TESSERACT_LANGS="tesseract-ocr-vie tesseract-ocr-jpn" .
# (tesseract-ocr already includes English `eng` by default)
ARG TESSERACT_LANGS="tesseract-ocr-vie"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

# Install only the tesseract binary and requested language packs (using apt cache mounts)
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && \
    apt-get install -y --no-install-recommends \
        tesseract-ocr \
        ${TESSERACT_LANGS} && \
    rm -rf /var/lib/apt/lists/*

# Create non-root user before COPY to avoid an extra layer from `chown -R`
RUN useradd --create-home --uid 1001 --shell /usr/sbin/nologin appuser

# Copy pre-installed virtualenv from builder stage
COPY --from=builder /opt/venv /opt/venv

WORKDIR /code
COPY --chown=appuser:appuser ./app /code/app

USER appuser

# WORKDIR must be /code/app because the codebase uses bare imports (`from core.db import ...`)
WORKDIR /code/app

EXPOSE 8000

# Healthcheck using Python stdlib (no need to install curl in the slim image)
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)" || exit 1

# Exec-form CMD so SIGTERM reaches uvicorn directly (graceful shutdown & clean DB pool disposal).
# Set WEB_CONCURRENCY=<n> at runtime to spawn multiple worker processes.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
