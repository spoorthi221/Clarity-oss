# =============================================================================
# Clarity API — Multi-stage Docker build
# =============================================================================
# Build:  docker build -t clarity-api .
# Run:    docker run -p 8000:8000 --env-file .env clarity-api
# =============================================================================

# ---------------------------------------------------------------------------
# Stage 1: Builder — install Python dependencies in a venv
# ---------------------------------------------------------------------------
FROM python:3.11-slim AS builder

WORKDIR /build

# System deps needed to compile some Python packages (numpy, pandas, etc.)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc g++ libffi-dev && \
    rm -rf /var/lib/apt/lists/*

# Create a virtualenv so we can copy it cleanly to the runtime stage
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY backend/requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# ---------------------------------------------------------------------------
# Stage 2: Runtime — slim image with only what we need
# ---------------------------------------------------------------------------
FROM python:3.11-slim AS runtime

LABEL maintainer="Clarity <eng@clarity.ai>"

# System libraries required at runtime:
#   - WeasyPrint needs pango, cairo, gdk-pixbuf
#   - General: curl for healthcheck
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libpangoft2-1.0-0 \
    libcairo2 \
    libgdk-pixbuf-2.0-0 \
    libffi8 \
    libglib2.0-0 \
    shared-mime-info \
    curl && \
    rm -rf /var/lib/apt/lists/*

# Copy virtualenv from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# App code
WORKDIR /app
COPY backend/ .

# Non-root user for security
RUN groupadd -r clarity && useradd -r -g clarity -d /app -s /sbin/nologin clarity && \
    chown -R clarity:clarity /app
USER clarity

EXPOSE 8000

# Docker-level health check (container orchestrators can also use /health)
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
