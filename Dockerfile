# syntax=docker/dockerfile:1
FROM python:3.11-slim

LABEL maintainer="Multimodal AI Workshop" \
      description="Building Agents with Eyes and Ears — Gemini & Google ADK Workshop"

# Prevent Python from writing .pyc files and buffer stdout/stderr
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8080 \
    MEMORY_DB_PATH=/tmp/workshop_memory.db

WORKDIR /app

# Install minimal system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user for container security
RUN useradd --create-home --shell /bin/bash appuser

# Install Python dependencies first for layer caching
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy project source (filtered by .dockerignore — no secrets or local DBs)
COPY --chown=appuser:appuser . .

USER appuser

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl --fail http://localhost:${PORT}/_stcore/health || exit 1

# Cloud Run injects $PORT (defaults to 8080). Launch Streamlit bound to 0.0.0.0:$PORT.
CMD ["sh", "-c", "streamlit run app/streamlit_app.py --server.port=${PORT:-8080} --server.address=0.0.0.0 --server.headless=true"]
