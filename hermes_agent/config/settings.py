"""Central config — all values from environment / .env"""
import os
from dotenv import load_dotenv

load_dotenv()

# ── Ollama / Gemma4:26b ──────────────────────────────────────────────────────
OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
GEMMA4_MODEL: str = os.getenv("GEMMA4_MODEL", "gemma4:26b")
GEMMA4_TEMPERATURE: float = float(os.getenv("GEMMA4_TEMPERATURE", "0.65"))
GEMMA4_CTX: int = int(os.getenv("GEMMA4_CTX", "32768"))

# ── Anthropic / Claude Opus 4.7 ──────────────────────────────────────────────
ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL: str = os.getenv("CLAUDE_MODEL", "claude-opus-4-7")

# ── Supabase (structured memory) ─────────────────────────────────────────────
SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
SUPABASE_KEY: str = os.getenv("SUPABASE_KEY", "")

# ── Pinecone (vector memory — primary) ───────────────────────────────────────
PINECONE_API_KEY: str = os.getenv("PINECONE_API_KEY", "")
PINECONE_INDEX: str = os.getenv("PINECONE_INDEX", "hermes-memory")

# ── Qdrant (vector memory — fallback) ────────────────────────────────────────
QDRANT_URL: str = os.getenv("QDRANT_URL", "")
QDRANT_KEY: str = os.getenv("QDRANT_KEY", "")

# ── Ollama embed model for memory ────────────────────────────────────────────
EMBED_MODEL: str = os.getenv("EMBED_MODEL", "nomic-embed-text")

# ── Firebase real-time dashboard ─────────────────────────────────────────────
FIREBASE_SERVICE_ACCOUNT: str = os.getenv("FIREBASE_SERVICE_ACCOUNT", "firebase-service-account.json")
FIREBASE_DB_URL: str = os.getenv("FIREBASE_DB_URL", "")

# ── LiveKit voice ─────────────────────────────────────────────────────────────
LIVEKIT_URL: str = os.getenv("LIVEKIT_URL", "")
LIVEKIT_API_KEY: str = os.getenv("LIVEKIT_API_KEY", "")
LIVEKIT_API_SECRET: str = os.getenv("LIVEKIT_API_SECRET", "")

# ── Telegram ──────────────────────────────────────────────────────────────────
TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_ALLOWED_USERS: list[str] = [
    u.strip() for u in os.getenv("TELEGRAM_ALLOWED_USERS", "").split(",") if u.strip()
]

# ── Discord ───────────────────────────────────────────────────────────────────
DISCORD_BOT_TOKEN: str = os.getenv("DISCORD_BOT_TOKEN", "")
DISCORD_ALLOWED_CHANNEL_IDS: list[str] = [
    c.strip() for c in os.getenv("DISCORD_ALLOWED_CHANNEL_IDS", "").split(",") if c.strip()
]

# ── WhatsApp / Twilio ─────────────────────────────────────────────────────────
TWILIO_ACCOUNT_SID: str = os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN: str = os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_WHATSAPP_FROM: str = os.getenv("TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886")
WHATSAPP_ALLOWED_NUMBERS: list[str] = [
    n.strip() for n in os.getenv("WHATSAPP_ALLOWED_NUMBERS", "").split(",") if n.strip()
]
WHATSAPP_PORT: int = int(os.getenv("WHATSAPP_PORT", "5001"))

# ── GCP ───────────────────────────────────────────────────────────────────────
GCP_PROJECT_ID: str = os.getenv("GCP_PROJECT_ID", "")
GCP_REGION: str = os.getenv("GCP_REGION", "us-central1")
GOOGLE_APPLICATION_CREDENTIALS: str = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "")

# ── Swarm ─────────────────────────────────────────────────────────────────────
MAX_CYCLES: int = int(os.getenv("MAX_CYCLES", "25"))
SWARM_AUTO_RUN: bool = os.getenv("SWARM_AUTO_RUN", "false").lower() == "true"
SWARM_INTERVAL_SEC: int = int(os.getenv("SWARM_INTERVAL_SEC", "60"))
