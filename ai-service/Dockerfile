FROM python:3.12-slim

# Prevent Python from writing .pyc files and buffer stdout/stderr
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

ENV HF_HOME=/var/cache/sandesh-models \
    HF_HUB_OFFLINE=1 \
    HF_HUB_DISABLE_TELEMETRY=1 \
    OMP_NUM_THREADS=2 \
    MKL_NUM_THREADS=2

# Install system dependencies (curl for container healthcheck)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user and group matching SANDESH convention
RUN groupadd -g 1000 sandesh && \
    useradd -u 1000 -g sandesh -s /bin/bash -m sandesh && \
    install -d -o sandesh -g sandesh "$HF_HOME"

WORKDIR /app

# Install Python dependencies
COPY requirements.txt requirements-translation.txt /app/
ARG INSTALL_LOCAL_MODELS=true
RUN pip install --no-cache-dir --upgrade pip && \
    if [ "$INSTALL_LOCAL_MODELS" = true ]; then \
        pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu -r requirements-translation.txt; \
    fi && \
    pip install --no-cache-dir -r requirements.txt && pip check

# Copy application source code
COPY --chown=sandesh:sandesh . /app/

USER sandesh

EXPOSE 8001

HEALTHCHECK --interval=10s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8001/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001", "--workers", "1"]
