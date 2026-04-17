# Hermes Agent v2 — GCP Cloud Run / VM / Kilo.ai
# Multi-stage: Ollama sidecar + Python app
# Memory: ~16GB for Gemma4:26b (use n2-highmem-16 or Cloud Run with 32Gi)

FROM python:3.11-slim AS base

# System deps + Ollama
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl wget git ca-certificates procps && \
    curl -fsSL https://ollama.com/install.sh | sh && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Python deps (cached layer)
COPY hermes_agent/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# App source
COPY hermes_agent/ ./hermes_agent/

# Firebase service account (mount as secret in GCP)
# COPY firebase-service-account.json ./firebase-service-account.json

# ── Environment defaults (override via Cloud Run env vars or Secret Manager) ─
ENV PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    GEMMA4_MODEL=gemma4:26b \
    OLLAMA_BASE_URL=http://localhost:11434 \
    GEMMA4_CTX=32768 \
    GEMMA4_TEMPERATURE=0.65 \
    SWARM_INTERVAL_SEC=60

EXPOSE 5001 11434

# ── Startup script ────────────────────────────────────────────────────────────
# 1. Start Ollama in background
# 2. Pull Gemma4:26b (cached in Docker layer on rebuild with --build-arg PULL_MODEL=1)
# 3. Pull nomic-embed-text for memory embeddings
# 4. Launch Hermes
CMD ["sh", "-c", "\
  ollama serve & \
  sleep 8 && \
  ollama pull ${GEMMA4_MODEL} && \
  ollama pull nomic-embed-text && \
  echo '✅ Models ready' && \
  python -m hermes_agent.main \
"]

# ── Health check ──────────────────────────────────────────────────────────────
HEALTHCHECK --interval=60s --timeout=30s --start-period=120s --retries=3 \
  CMD curl -sf http://localhost:11434/api/tags || exit 1
