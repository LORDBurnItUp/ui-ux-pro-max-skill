"""
Hermes Agent — main entrypoint.

Modes:
    python hermes_agent/main.py              # Full stack (bots + optional swarm)
    python hermes_agent/main.py --swarm      # Swarm-only (no bots)
    python hermes_agent/main.py --swarm --cycles 10
    python hermes_agent/main.py --status     # Print status and exit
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
    """Full-stack launch: GCP + HermesAgent + IntegrationHub."""
    from hermes_agent.config.settings import GCP_PROJECT_ID, GCP_REGION, SWARM_AUTO_RUN
    from hermes_agent.core.hermes_agent import HermesAgent
    from hermes_agent.gcp.gcp_connector import GCPConnector
    from hermes_agent.integrations.hub import IntegrationHub

    logger.info("⚡ HERMES AGENT STARTING")

    # GCP (optional)
    gcp: GCPConnector | None = None
    if GCP_PROJECT_ID:
        gcp = GCPConnector(GCP_PROJECT_ID, GCP_REGION)
        gcp.init()
        gcp.create_swarm_table()
        logger.info("GCP connected: %s", gcp.health_check())

    # Core agent
    hermes = HermesAgent()
    logger.info("HermesAgent initialized. Model: claude-opus-4-7 + gemma4:26b swarm.")

    # Auto-run swarm in background if enabled
    if SWARM_AUTO_RUN:
        def _swarm_loop() -> None:
            while True:
                try:
                    state = hermes.run_swarm_cycle()
                    logger.info(
                        "Swarm cycle %d | profit=$%.2f | continent=%s",
                        state["cycle"],
                        state["profit"],
                        state["continent"],
                    )
                    if gcp:
                        gcp.log_swarm_cycle(
                            state["cycle"],
                            state["profit"],
                            state["continent"],
                            state.get("intel", ""),
                            state["messages"],
                        )
                except Exception as exc:
                    logger.error("Swarm cycle error: %s", exc)
                time.sleep(2)

        t = threading.Thread(target=_swarm_loop, name="swarm-loop", daemon=True)
        t.start()
        logger.info("Swarm auto-run loop started.")

    # Integration hub
    hub = IntegrationHub(hermes)
    logger.info("IntegrationHub ready. Starting all bots...")
    hub.start_all()


def main() -> None:
    parser = argparse.ArgumentParser(description="Hermes Agent")
    parser.add_argument("--swarm", action="store_true", help="Run swarm-only mode")
    parser.add_argument("--cycles", type=int, default=25, help="Swarm cycles (default 25)")
    parser.add_argument("--status", action="store_true", help="Print config and exit")
    args = parser.parse_args()

    if args.status:
        from hermes_agent.config.settings import (
            GEMMA4_MODEL, CLAUDE_MODEL, OLLAMA_BASE_URL,
            TELEGRAM_BOT_TOKEN, DISCORD_BOT_TOKEN, TWILIO_ACCOUNT_SID,
            GCP_PROJECT_ID, MAX_CYCLES,
        )
        print("=== HERMES CONFIG ===")
        print(f"Gemma4 Model : {GEMMA4_MODEL}")
        print(f"Ollama URL   : {OLLAMA_BASE_URL}")
        print(f"Claude Model : {CLAUDE_MODEL}")
        print(f"Telegram     : {'✓' if TELEGRAM_BOT_TOKEN else '✗'}")
        print(f"Discord      : {'✓' if DISCORD_BOT_TOKEN else '✗'}")
        print(f"WhatsApp     : {'✓' if TWILIO_ACCOUNT_SID else '✗'}")
        print(f"GCP Project  : {GCP_PROJECT_ID or '(not set)'}")
        print(f"Max Cycles   : {MAX_CYCLES}")
        sys.exit(0)

    if args.swarm:
        from hermes_agent.core.ultimate_gemma_brain import run_swarm
        run_swarm(cycles=args.cycles)
        return

    start_hermes()


if __name__ == "__main__":
    main()
