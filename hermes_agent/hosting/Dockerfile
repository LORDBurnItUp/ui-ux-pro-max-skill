# Hermes Agent — Docker image for Kilo.ai / GCP Cloud Run / self-hosted
FROM python:3.11-slim

WORKDIR /app

# Install Ollama
RUN apt-get update && apt-get install -y curl wget git && \
    curl -fsSL https://ollama.com/install.sh | sh && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

# Python deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source
COPY hermes_agent/ ./hermes_agent/
COPY main.py .

# Pull Gemma4 model at build time (optional — can also pull at runtime)
# RUN ollama serve & sleep 5 && ollama pull gemma4:26b

EXPOSE 5001

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

# Startup: serve Ollama in background, then launch Hermes
CMD ["sh", "-c", "ollama serve & sleep 5 && ollama pull ${GEMMA4_MODEL:-gemma4:26b} && python main.py"]
