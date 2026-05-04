# ──────────────────────────────────────────────────────────────────────────────
# IMS Backend — Dockerfile
# Multi-stage build: install deps → copy app → run uvicorn
# ──────────────────────────────────────────────────────────────────────────────

FROM python:3.11-slim AS base

# Prevent Python from writing .pyc files and enable unbuffered output
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# ── Stage 1: Install dependencies ────────────────────────────────────────────
FROM base AS deps

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# ── Stage 2: Application ─────────────────────────────────────────────────────
FROM deps AS app

# Copy application code
COPY app/ ./app/
COPY sample_data/ ./sample_data/

# Expose FastAPI port
EXPOSE 8000

# Health check — verifies the /health endpoint is reachable
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

# Run with uvicorn
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
