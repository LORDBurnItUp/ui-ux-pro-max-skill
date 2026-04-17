"""
Hermes Agent v2 — main entrypoint

Modes:
  python hermes_agent/main.py               Full stack (bots + optional auto-swarm)
  python hermes_agent/main.py --swarm       Swarm-only (no bots), 25 cycles
  python hermes_agent/main.py --swarm --cycles 10
  python hermes_agent/main.py --signals     Run signal scan and exit
  python hermes_agent/main.py --status      Print config and exit
  python hermes_agent/main.py --memory      Test memory backends and exit
"""
from __future__ import annotations

import argparse
import logging
import sys
import threading
import time

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("hermes.main")


def start_hermes() -> None:
    """Full-stack launch: GCP + HermesAgent + IntegrationHub + optional swarm loop."""
    from hermes_agent.config.settings import (
        GCP_PROJECT_ID, GCP_REGION,
        SWARM_AUTO_RUN, SWARM_INTERVAL_SEC,
    )
    from hermes_agent.core.hermes_agent import HermesAgent
    from hermes_agent.gcp.gcp_connector import GCPConnector
    from hermes_agent.integrations.hub import IntegrationHub

    logger.info("=" * 55)
    logger.info("  HERMES AGENT v2 — STARTING")
    logger.info("  Gemma4:26b swarm + Claude Opus 4.7 supervisor")
    logger.info("=" * 55)

    # GCP (optional)
    if GCP_PROJECT_ID:
        gcp = GCPConnector(GCP_PROJECT_ID, GCP_REGION)
        gcp.init()
        gcp.create_swarm_table()
        logger.info("GCP: %s", gcp.health_check())

    # Core agent (initializes memory + firebase inside)
    hermes = HermesAgent()
    logger.info("HermesAgent ready. Status: %s", hermes.get_status())

    # Background swarm auto-runner
    if SWARM_AUTO_RUN:
        def _swarm_loop() -> None:
            while True:
                try:
                    state = hermes.run_swarm_cycle()
                    logger.info(
                        "Swarm cycle %d | $%.2f | %s | leads=%d signals=%d",
                        state["cycle"], state["profit"], state["continent"],
                        len(state.get("leads", [])), len(state.get("signals", [])),
                    )
                except Exception as exc:
                    logger.error("Swarm loop error: %s", exc)
                time.sleep(SWARM_INTERVAL_SEC)

        t = threading.Thread(target=_swarm_loop, name="swarm-auto", daemon=True)
        t.start()
        logger.info("Swarm auto-loop started (interval=%ds).", SWARM_INTERVAL_SEC)

    # Platform bots
    hub = IntegrationHub(hermes)
    hub.start_all()


def main() -> None:
    parser = argparse.ArgumentParser(description="Hermes Agent v2")
    parser.add_argument("--swarm", action="store_true", help="Run swarm-only mode")
    parser.add_argument("--cycles", type=int, default=25)
    parser.add_argument("--signals", action="store_true", help="Run signal scan and exit")
    parser.add_argument("--status", action="store_true", help="Print config and exit")
    parser.add_argument("--memory", action="store_true", help="Test memory backends")
    parser.add_argument("--continent", default="NORTH_AMERICA", help="Continent for signal scan")
    args = parser.parse_args()

    if args.status:
        from hermes_agent.config.settings import (
            GEMMA4_MODEL, CLAUDE_MODEL, OLLAMA_BASE_URL,
            TELEGRAM_BOT_TOKEN, DISCORD_BOT_TOKEN, TWILIO_ACCOUNT_SID,
            GCP_PROJECT_ID, MAX_CYCLES, SUPABASE_URL, PINECONE_API_KEY,
            QDRANT_URL, FIREBASE_DB_URL, LIVEKIT_URL,
        )
        def ok(v): return "✓" if v else "✗"
        print("\n=== HERMES CONFIG ===")
        print(f"Gemma4 Model   : {GEMMA4_MODEL}")
        print(f"Ollama URL     : {OLLAMA_BASE_URL}")
        print(f"Claude Model   : {CLAUDE_MODEL}")
        print(f"Telegram       : {ok(TELEGRAM_BOT_TOKEN)}")
        print(f"Discord        : {ok(DISCORD_BOT_TOKEN)}")
        print(f"WhatsApp       : {ok(TWILIO_ACCOUNT_SID)}")
        print(f"LiveKit        : {ok(LIVEKIT_URL)}")
        print(f"Supabase       : {ok(SUPABASE_URL)}")
        print(f"Pinecone       : {ok(PINECONE_API_KEY)}")
        print(f"Qdrant         : {ok(QDRANT_URL)}")
        print(f"Firebase       : {ok(FIREBASE_DB_URL)}")
        print(f"GCP Project    : {GCP_PROJECT_ID or '(not set)'}")
        print(f"Max Cycles     : {MAX_CYCLES}")
        sys.exit(0)

    if args.memory:
        from hermes_agent.config.settings import (
            SUPABASE_URL, SUPABASE_KEY, PINECONE_API_KEY, PINECONE_INDEX,
            QDRANT_URL, QDRANT_KEY, OLLAMA_BASE_URL,
        )
        from hermes_agent.core.memory import HermesMemory
        mem = HermesMemory(SUPABASE_URL, SUPABASE_KEY, PINECONE_API_KEY, PINECONE_INDEX,
                           QDRANT_URL, QDRANT_KEY, OLLAMA_BASE_URL)
        mem.init()
        print("\n=== MEMORY HEALTH ===")
        print(mem.health_check())
        sys.exit(0)

    if args.signals:
        from hermes_agent.core.money_strategies import SignalEngine
        engine = SignalEngine()
        print(f"\nScanning {args.continent} watchlist...")
        signals = engine.scan_watchlist(args.continent)
        print(f"\n{'='*50}")
        for s in signals:
            print(f"{s.symbol:<12} {s.direction:<6} {s.confidence:.0f}%  RSI:{s.rsi:.1f}  ${s.price:.4f}")
        print(f"{'='*50}")
        print(f"Total signals: {len(signals)}")
        sys.exit(0)

    if args.swarm:
        from hermes_agent.core.ultimate_gemma_brain import run_swarm
        run_swarm(cycles=args.cycles)
        return

    start_hermes()


if __name__ == "__main__":
    main()
