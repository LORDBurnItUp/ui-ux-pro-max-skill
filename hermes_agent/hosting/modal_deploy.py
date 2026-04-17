"""
Hermes Modal Deployment — Kilo.ai / Modal.com
Runs the full Hermes stack (Ollama sidecar + bots) in a single Modal app.

Deploy:
    modal deploy hermes_agent/hosting/modal_deploy.py

Run once:
    modal run hermes_agent/hosting/modal_deploy.py::run_hermes
"""
from __future__ import annotations

import modal

# ─── App & Image ─────────────────────────────────────────────────────────────

app = modal.App("hermes-agent")

hermes_image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("curl", "wget", "git")
    # Install Ollama CLI
    .run_commands("curl -fsSL https://ollama.com/install.sh | sh")
    .pip_install(
        # Core LangGraph / LangChain
        "langgraph>=0.2.0",
        "langchain-core>=0.3.0",
        "langchain-ollama>=0.2.0",
        # Anthropic
        "anthropic>=0.40.0",
        # Telegram
        "python-telegram-bot[job-queue]>=21.0",
        # Discord
        "discord.py>=2.4.0",
        # WhatsApp / Twilio
        "twilio>=9.0.0",
        "flask>=3.0.0",
        # GCP
        "google-cloud-aiplatform>=1.60.0",
        "google-cloud-run>=0.10.0",
        "google-cloud-bigquery>=3.20.0",
        # Utilities
        "python-dotenv>=1.0.0",
    )
    .copy_local_dir("hermes_agent", "/app/hermes_agent")
)

# ─── Secrets ─────────────────────────────────────────────────────────────────
# Create these in Modal dashboard: modal secret create hermes-secrets
hermes_secrets = modal.Secret.from_name("hermes-secrets")

# ─── Functions ───────────────────────────────────────────────────────────────

@app.function(
    image=hermes_image,
    secrets=[hermes_secrets],
    timeout=86400,           # 24h — long-running agent
    cpu=4,
    memory=16384,            # 16 GB for Gemma4:26b
    gpu="A10G",              # GPU acceleration for Ollama
)
def run_hermes() -> None:
    """Pull Gemma4 model and launch the full Hermes stack."""
    import subprocess
    import sys
    import os

    sys.path.insert(0, "/app")
    os.chdir("/app")

    # Pull Gemma4 model via Ollama
    model = os.getenv("GEMMA4_MODEL", "gemma4:26b")
    print(f"Pulling {model} via Ollama...")
    subprocess.run(["ollama", "pull", model], check=True)
    print(f"{model} ready.")

    from hermes_agent.main import start_hermes
    start_hermes()


@app.function(
    image=hermes_image,
    secrets=[hermes_secrets],
    timeout=3600,
    cpu=4,
    memory=16384,
    gpu="A10G",
)
def run_swarm_only(cycles: int = 10) -> dict:
    """Run swarm cycles without bots (useful for testing)."""
    import subprocess, sys, os

    sys.path.insert(0, "/app")
    os.chdir("/app")

    model = os.getenv("GEMMA4_MODEL", "gemma4:26b")
    subprocess.run(["ollama", "pull", model], check=True)

    from hermes_agent.core.ultimate_gemma_brain import run_swarm
    state = run_swarm(cycles=cycles)
    return {"profit": state["profit"], "cycle": state["cycle"]}


# ─── Local entrypoint ─────────────────────────────────────────────────────────

@app.local_entrypoint()
def main() -> None:
    print("Deploying Hermes to Modal...")
    run_hermes.remote()
