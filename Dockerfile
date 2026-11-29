# syntax=docker/dockerfile:1

# ==============================================================================
# Stage 1: Builder — cài thư viện vào virtualenv riêng để tận dụng BuildKit cache
# ==============================================================================
FROM python:3.11-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /build
COPY requirements.txt .

# Dùng BuildKit cache mount cho pip để rebuild cực nhanh khi cập nhật requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --upgrade pip && \
    pip install -r requirements.txt

# ==============================================================================
# Stage 2: Runtime — image nhẹ, chỉ chứa Python runtime + Tesseract + app code
# ==============================================================================
FROM python:3.11-slim AS runtime

# Tuỳ biến gói ngôn ngữ Tesseract khi build nếu dự án cần thêm ngôn ngữ khác:
#   docker build --build-arg TESSERACT_LANGS="tesseract-ocr-vie tesseract-ocr-jpn" .
# (tesseract-ocr đã bao gồm sẵn tiếng Anh `eng`)
ARG TESSERACT_LANGS="tesseract-ocr-vie"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

# Chỉ cài binary tesseract + gói ngôn ngữ cần thiết (dùng cache mount cho apt)
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && \
    apt-get install -y --no-install-recommends \
        tesseract-ocr \
        ${TESSERACT_LANGS} && \
    rm -rf /var/lib/apt/lists/*

# Tạo user không có quyền root trước khi COPY để tránh tốn thêm layer từ `chown -R`
RUN useradd --create-home --uid 1001 --shell /usr/sbin/nologin appuser

# Copy toàn bộ virtualenv đã cài sẵn từ stage builder
COPY --from=builder /opt/venv /opt/venv

WORKDIR /code
COPY --chown=appuser:appuser ./app /code/app

USER appuser

# WORKDIR phải là /code/app vì code dùng import trần (`from core.db import ...`)
WORKDIR /code/app

EXPOSE 8000

# Healthcheck dùng stdlib Python (không cần cài thêm curl vào image slim)
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)" || exit 1

# Dùng exec-form để SIGTERM đi thẳng tới uvicorn (graceful shutdown, đóng DB pool sạch).
# Có thể truyền biến môi trường WEB_CONCURRENCY=<n> lúc chạy để bật nhiều worker.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
