#!/data/data/com.termux/files/usr/bin/bash
# =============================================================================
#  HERMES AGENT — Termux (Android) Setup
#  Runs the swarm directly on Android via Termux
#
#  Requirements:
#    - Termux app from F-Droid (NOT Google Play — outdated)
#    - 8+ GB free storage, 6+ GB RAM recommended
#    - Android 10+ (ARM64)
#
#  Note on model size:
#    Gemma4:26b needs ~16GB RAM — most phones won't handle it.
#    We'll use gemma4:9b for mobile (still powerful), with a flag to use 26b.
#
#  Usage:
#    chmod +x termux_setup.sh
#    ./termux_setup.sh          # Mobile mode (gemma4:9b)
#    ./termux_setup.sh --full   # Full mode (gemma4:26b) — needs 12+ GB RAM
# =============================================================================

FULL_MODE="${1:-}"
MODEL="gemma4:9b"
[ "$FULL_MODE" = "--full" ] && MODEL="gemma4:26b"

BOLD="\033[1m"
GREEN="\033[0;32m"
CYAN="\033[0;36m"
YELLOW="\033[0;33m"
RESET="\033[0m"

log()  { echo -e "${BOLD}[HERMES]${RESET} $1"; }
ok()   { echo -e "${GREEN}✅ $1${RESET}"; }
info() { echo -e "${CYAN}ℹ  $1${RESET}"; }
warn() { echo -e "${YELLOW}⚠  $1${RESET}"; }

# ── Step 1: Termux packages ──────────────────────────────────────────────────
log "Updating Termux packages..."
pkg update -y && pkg upgrade -y
pkg install -y python python-pip git curl wget proot-distro openssh
ok "Termux packages installed"

# ── Step 2: Install Ollama via proot (Ubuntu in Termux) ─────────────────────
log "Setting up Ubuntu proot environment for Ollama..."
proot-distro install ubuntu 2>/dev/null || true

# Create Ollama installer script inside Ubuntu
proot-distro login ubuntu -- bash -c "
  apt-get update -qq &&
  apt-get install -y curl git python3 python3-pip -qq &&
  curl -fsSL https://ollama.com/install.sh | sh
"
ok "Ollama installed in Ubuntu proot"

# Create wrapper to run Ollama from Termux
cat > "$HOME/ollama" <<'WRAPPER'
#!/data/data/com.termux/files/usr/bin/bash
proot-distro login ubuntu -- ollama "$@"
WRAPPER
chmod +x "$HOME/ollama"
export PATH="$HOME:$PATH"
echo 'export PATH="$HOME:$PATH"' >> "$HOME/.bashrc"
ok "Ollama wrapper created"

# ── Step 3: Start Ollama + pull model ───────────────────────────────────────
log "Starting Ollama server in background..."
proot-distro login ubuntu -- ollama serve &>/dev/null &
sleep 8

log "Pulling model: ${MODEL} (this may take a while)..."
info "Gemma4:9b ≈ 5.5GB | Gemma4:26b ≈ 16GB"
proot-distro login ubuntu -- ollama pull "${MODEL}"
proot-distro login ubuntu -- ollama pull nomic-embed-text
ok "Models pulled"

# ── Step 4: Python deps ──────────────────────────────────────────────────────
log "Installing Python dependencies..."
pip install --upgrade pip
pip install \
  langgraph \
  langchain-core \
  langchain-ollama \
  anthropic \
  "python-telegram-bot[job-queue]" \
  "discord.py" \
  twilio \
  flask \
  yfinance \
  python-dotenv \
  supabase \
  pinecone-client \
  qdrant-client \
  firebase-admin \
  requests
ok "Python deps installed"

# ── Step 5: Clone or update Hermes ──────────────────────────────────────────
HERMES_DIR="$HOME/hermes-agent"
if [ -d "$HERMES_DIR" ]; then
  log "Updating existing Hermes installation..."
  cd "$HERMES_DIR" && git pull origin main
else
  log "Cloning Hermes Agent..."
  # Replace with your actual repo URL
  git clone https://github.com/LORDBurnItUp/ui-ux-pro-max-skill "$HERMES_DIR"
fi
ok "Hermes source ready: $HERMES_DIR"

# ── Step 6: Configure .env ───────────────────────────────────────────────────
if [ ! -f "$HERMES_DIR/.env" ]; then
  cp "$HERMES_DIR/hermes_agent/.env.example" "$HERMES_DIR/.env"
  warn "Edit your .env file: nano $HERMES_DIR/.env"
fi

# Patch Ollama URL for proot
sed -i "s|OLLAMA_BASE_URL=.*|OLLAMA_BASE_URL=http://localhost:11434|" "$HERMES_DIR/.env"
sed -i "s|GEMMA4_MODEL=.*|GEMMA4_MODEL=${MODEL}|" "$HERMES_DIR/.env"

# ── Step 7: Create run scripts ───────────────────────────────────────────────
cat > "$HOME/hermes-run.sh" <<RUNSCRIPT
#!/data/data/com.termux/files/usr/bin/bash
# Start Ollama in proot background
proot-distro login ubuntu -- ollama serve &>/dev/null &
sleep 6
# Launch Hermes
cd $HERMES_DIR
PYTHONPATH=$HERMES_DIR python hermes_agent/main.py "\$@"
RUNSCRIPT
chmod +x "$HOME/hermes-run.sh"

cat > "$HOME/hermes-swarm.sh" <<SWARMSCRIPT
#!/data/data/com.termux/files/usr/bin/bash
proot-distro login ubuntu -- ollama serve &>/dev/null &
sleep 6
cd $HERMES_DIR
PYTHONPATH=$HERMES_DIR python hermes_agent/main.py --swarm --cycles \${1:-10}
SWARMSCRIPT
chmod +x "$HOME/hermes-swarm.sh"

cat > "$HOME/hermes-signals.sh" <<SIGSCRIPT
#!/data/data/com.termux/files/usr/bin/bash
proot-distro login ubuntu -- ollama serve &>/dev/null &
sleep 6
cd $HERMES_DIR
PYTHONPATH=$HERMES_DIR python hermes_agent/main.py --signals --continent \${1:-NORTH_AMERICA}
SIGSCRIPT
chmod +x "$HOME/hermes-signals.sh"

# ── Step 8: Keep-alive (optional, for 24/7 on Android) ──────────────────────
log "Setting up Termux:Boot for auto-start..."
mkdir -p "$HOME/.termux/boot"
cat > "$HOME/.termux/boot/hermes.sh" <<BOOT
#!/data/data/com.termux/files/usr/bin/bash
# Runs on phone boot via Termux:Boot app
termux-wake-lock
$HOME/hermes-run.sh --swarm &
BOOT
chmod +x "$HOME/.termux/boot/hermes.sh"

# ── Summary ──────────────────────────────────────────────────────────────────
echo ""
echo -e "${BOLD}${GREEN}═══════════════════════════════════════${RESET}"
echo -e "${BOLD}  HERMES AGENT — TERMUX READY${RESET}"
echo -e "${GREEN}═══════════════════════════════════════${RESET}"
echo ""
echo "  Model: ${MODEL}"
echo ""
echo "  Commands:"
echo "    ~/hermes-run.sh              Full stack (bots)"
echo "    ~/hermes-swarm.sh 10         10 swarm cycles"
echo "    ~/hermes-signals.sh EUROPE   Signal scan"
echo ""
echo "  Edit config:   nano $HERMES_DIR/.env"
echo ""
warn "For 24/7: Install Termux:Boot from F-Droid + enable in settings"
warn "For best perf: keep phone plugged in + disable battery optimization for Termux"
