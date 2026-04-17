#!/usr/bin/env bash
# =============================================================================
#  HERMES AGENT — GCP Deployment Script
#  Deploys to Google Cloud Run (CPU/GPU) or Compute Engine VM
#
#  Usage:
#    chmod +x gcp_deploy.sh
#    ./gcp_deploy.sh [cloud-run | vm]
#
#  Prerequisites:
#    - gcloud CLI authenticated: gcloud auth login
#    - Docker installed
#    - .env file filled in
# =============================================================================
set -euo pipefail

# ── Config (edit these) ──────────────────────────────────────────────────────
PROJECT_ID="${GCP_PROJECT_ID:-your-gcp-project-id}"
REGION="${GCP_REGION:-us-central1}"
SERVICE_NAME="hermes-agent"
IMAGE="gcr.io/${PROJECT_ID}/${SERVICE_NAME}:latest"
DEPLOY_MODE="${1:-cloud-run}"   # cloud-run | vm

# Cloud Run settings
CR_MEMORY="32Gi"
CR_CPU="8"
CR_TIMEOUT="3600"
CR_MIN_INSTANCES="1"
CR_MAX_INSTANCES="3"

# VM settings (for full Gemma4:26b GPU support)
VM_NAME="hermes-vm"
VM_ZONE="${REGION}-a"
VM_MACHINE="n2-highmem-16"    # 16 vCPU, 128GB RAM — cost ~$0.88/hr
VM_GPU_MACHINE="a2-highgpu-1g" # A100 GPU — cost ~$3.67/hr (faster inference)
VM_DISK="100"
VM_IMAGE="projects/cos-cloud/global/images/family/cos-stable"

BOLD="\033[1m"
GREEN="\033[0;32m"
YELLOW="\033[0;33m"
RESET="\033[0m"

log() { echo -e "${BOLD}[HERMES]${RESET} $1"; }
ok()  { echo -e "${GREEN}✅ $1${RESET}"; }
warn(){ echo -e "${YELLOW}⚠️  $1${RESET}"; }

# ── Step 0: Prereqs ──────────────────────────────────────────────────────────
log "Checking prerequisites..."
command -v gcloud &>/dev/null || { echo "Install gcloud CLI"; exit 1; }
command -v docker &>/dev/null || { echo "Install Docker"; exit 1; }

gcloud config set project "${PROJECT_ID}"
gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  containerregistry.googleapis.com \
  secretmanager.googleapis.com \
  compute.googleapis.com \
  --quiet
ok "GCP APIs enabled"

# ── Step 1: Upload secrets to Secret Manager ─────────────────────────────────
log "Uploading secrets to Secret Manager..."
upload_secret() {
  local name=$1 value=$2
  if [ -z "$value" ]; then return; fi
  echo -n "$value" | gcloud secrets create "$name" --data-file=- --quiet 2>/dev/null || \
  echo -n "$value" | gcloud secrets versions add "$name" --data-file=- --quiet
}

source .env 2>/dev/null || warn ".env not found — using shell environment"

upload_secret "hermes-anthropic-key"   "${ANTHROPIC_API_KEY:-}"
upload_secret "hermes-telegram-token"  "${TELEGRAM_BOT_TOKEN:-}"
upload_secret "hermes-discord-token"   "${DISCORD_BOT_TOKEN:-}"
upload_secret "hermes-twilio-sid"      "${TWILIO_ACCOUNT_SID:-}"
upload_secret "hermes-twilio-token"    "${TWILIO_AUTH_TOKEN:-}"
upload_secret "hermes-supabase-url"    "${SUPABASE_URL:-}"
upload_secret "hermes-supabase-key"    "${SUPABASE_KEY:-}"
upload_secret "hermes-pinecone-key"    "${PINECONE_API_KEY:-}"
upload_secret "hermes-firebase-url"    "${FIREBASE_DB_URL:-}"
ok "Secrets uploaded"

# ── Step 2: Build & push Docker image ────────────────────────────────────────
log "Building Docker image: ${IMAGE}"
# Build from repo root
cd "$(dirname "$0")/../.."

docker build \
  -t "${IMAGE}" \
  -f hermes_agent/hosting/Dockerfile \
  --platform linux/amd64 \
  .

log "Pushing to GCR..."
docker push "${IMAGE}"
ok "Image pushed: ${IMAGE}"

# ── Step 3a: Deploy to Cloud Run ─────────────────────────────────────────────
deploy_cloud_run() {
  log "Deploying to Cloud Run (${REGION})..."

  # Build env vars from .env
  ENV_VARS="GEMMA4_MODEL=gemma4:26b"
  ENV_VARS+=",OLLAMA_BASE_URL=http://localhost:11434"
  ENV_VARS+=",GEMMA4_CTX=32768"
  ENV_VARS+=",SWARM_AUTO_RUN=${SWARM_AUTO_RUN:-false}"
  ENV_VARS+=",MAX_CYCLES=${MAX_CYCLES:-25}"
  ENV_VARS+=",GCP_PROJECT_ID=${PROJECT_ID}"
  ENV_VARS+=",GCP_REGION=${REGION}"
  [ -n "${PINECONE_INDEX:-}" ] && ENV_VARS+=",PINECONE_INDEX=${PINECONE_INDEX}"
  [ -n "${GCP_PROJECT_ID:-}" ] && ENV_VARS+=",GCP_PROJECT_ID=${GCP_PROJECT_ID}"

  gcloud run deploy "${SERVICE_NAME}" \
    --image "${IMAGE}" \
    --platform managed \
    --region "${REGION}" \
    --memory "${CR_MEMORY}" \
    --cpu "${CR_CPU}" \
    --timeout "${CR_TIMEOUT}" \
    --min-instances "${CR_MIN_INSTANCES}" \
    --max-instances "${CR_MAX_INSTANCES}" \
    --concurrency 1 \
    --port 5001 \
    --set-env-vars "${ENV_VARS}" \
    --set-secrets \
      "ANTHROPIC_API_KEY=hermes-anthropic-key:latest,\
TELEGRAM_BOT_TOKEN=hermes-telegram-token:latest,\
DISCORD_BOT_TOKEN=hermes-discord-token:latest,\
TWILIO_ACCOUNT_SID=hermes-twilio-sid:latest,\
TWILIO_AUTH_TOKEN=hermes-twilio-token:latest,\
SUPABASE_URL=hermes-supabase-url:latest,\
SUPABASE_KEY=hermes-supabase-key:latest,\
PINECONE_API_KEY=hermes-pinecone-key:latest,\
FIREBASE_DB_URL=hermes-firebase-url:latest" \
    --no-allow-unauthenticated \
    --quiet

  URL=$(gcloud run services describe "${SERVICE_NAME}" \
    --region "${REGION}" --format "value(status.url)")
  ok "Cloud Run deployed: ${URL}"
  echo ""
  warn "IMPORTANT: Cloud Run has 32GB RAM limit — Gemma4:26b may require VM mode."
  warn "For production, use: ./gcp_deploy.sh vm"
}

# ── Step 3b: Deploy to Compute Engine VM ─────────────────────────────────────
deploy_vm() {
  log "Creating GCE VM: ${VM_NAME} (${VM_MACHINE}) in ${VM_ZONE}..."

  # Check if VM exists
  if gcloud compute instances describe "${VM_NAME}" --zone="${VM_ZONE}" &>/dev/null; then
    warn "VM ${VM_NAME} already exists — updating container..."
    gcloud compute instances update-container "${VM_NAME}" \
      --zone="${VM_ZONE}" \
      --container-image="${IMAGE}"
    ok "VM container updated."
    return
  fi

  # Create VM with Container-Optimized OS
  gcloud compute instances create-with-container "${VM_NAME}" \
    --zone="${VM_ZONE}" \
    --machine-type="${VM_MACHINE}" \
    --boot-disk-size="${VM_DISK}GB" \
    --boot-disk-type="pd-ssd" \
    --container-image="${IMAGE}" \
    --container-restart-policy=always \
    --container-env="\
GEMMA4_MODEL=gemma4:26b,\
OLLAMA_BASE_URL=http://localhost:11434,\
SWARM_AUTO_RUN=${SWARM_AUTO_RUN:-true},\
MAX_CYCLES=${MAX_CYCLES:-25},\
GCP_PROJECT_ID=${PROJECT_ID},\
GCP_REGION=${REGION}" \
    --tags=hermes-agent \
    --scopes=cloud-platform \
    --metadata=google-logging-enabled=true

  # Firewall rule for WhatsApp webhook
  gcloud compute firewall-rules create allow-hermes-webhook \
    --allow tcp:5001 \
    --target-tags hermes-agent \
    --description "Hermes WhatsApp webhook" \
    --quiet 2>/dev/null || true

  VM_IP=$(gcloud compute instances describe "${VM_NAME}" \
    --zone="${VM_ZONE}" \
    --format="get(networkInterfaces[0].accessConfigs[0].natIP)")
  ok "VM created: ${VM_IP}"
  echo ""
  log "VM Commands:"
  echo "  SSH:     gcloud compute ssh ${VM_NAME} --zone ${VM_ZONE}"
  echo "  Logs:    gcloud compute ssh ${VM_NAME} --zone ${VM_ZONE} -- 'docker logs hermes-agent -f'"
  echo "  Webhook: http://${VM_IP}:5001/whatsapp"
}

# ── Step 4: Cost-optimization tips ───────────────────────────────────────────
cost_tips() {
  echo ""
  log "💰 COST OPTIMIZATION TIPS:"
  echo "  1. Use preemptible VM: add --preemptible to VM create (saves 60-90%)"
  echo "  2. Schedule VM shutdown at night: Cloud Scheduler + startup/stop scripts"
  echo "  3. Cloud Run scales to 0 when idle (set --min-instances 0 for dev)"
  echo "  4. Use Gemma4:9b on low-traffic hours (set GEMMA4_MODEL=gemma4:9b)"
  echo "  5. Cache Ollama model in persistent disk (already done via volume)"
  echo "  6. Estimated cost: VM n2-highmem-16 ≈ \$0.88/hr = \$633/mo (24/7)"
  echo "                      Preemptible n2-highmem-16 ≈ \$0.26/hr = \$187/mo"
}

# ── Run ───────────────────────────────────────────────────────────────────────
case "${DEPLOY_MODE}" in
  cloud-run) deploy_cloud_run ;;
  vm)        deploy_vm ;;
  *)         echo "Usage: $0 [cloud-run|vm]"; exit 1 ;;
esac

cost_tips
ok "Hermes deployed! 🚀"
