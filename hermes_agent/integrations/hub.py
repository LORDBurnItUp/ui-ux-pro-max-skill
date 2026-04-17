"""
IntegrationHub — starts all three platform bots concurrently.
Telegram runs its own event loop (blocking). Discord and WhatsApp run in threads.
"""
from __future__ import annotations

import logging
import threading

from hermes_agent.config.settings import (
    DISCORD_BOT_TOKEN,
    TELEGRAM_BOT_TOKEN,
    TWILIO_ACCOUNT_SID,
    WHATSAPP_PORT,
)
from hermes_agent.integrations.discord_bot import HermesDiscord
from hermes_agent.integrations.telegram_bot import TelegramBot
from hermes_agent.integrations.whatsapp_bot import WhatsAppBot

logger = logging.getLogger(__name__)


class IntegrationHub:
    def __init__(self, hermes) -> None:
        self.hermes = hermes
        self._threads: list[threading.Thread] = []

        self.telegram: TelegramBot | None = None
        self.discord: HermesDiscord | None = None
        self.whatsapp: WhatsAppBot | None = None

        self._init_bots()

    def _init_bots(self) -> None:
        if TELEGRAM_BOT_TOKEN:
            self.telegram = TelegramBot(self.hermes)
            logger.info("Telegram bot initialized.")
        else:
            logger.warning("TELEGRAM_BOT_TOKEN not set — Telegram disabled.")

        if DISCORD_BOT_TOKEN:
            self.discord = HermesDiscord(self.hermes)
            logger.info("Discord bot initialized.")
        else:
            logger.warning("DISCORD_BOT_TOKEN not set — Discord disabled.")

        if TWILIO_ACCOUNT_SID:
            self.whatsapp = WhatsAppBot(self.hermes)
            logger.info("WhatsApp bot initialized.")
        else:
            logger.warning("TWILIO_ACCOUNT_SID not set — WhatsApp disabled.")

    def start_all(self) -> None:
        """Launch Discord and WhatsApp in background threads; run Telegram in main thread."""

        if self.discord:
            t = threading.Thread(
                target=self.discord.start_bot, name="discord-thread", daemon=True
            )
            t.start()
            self._threads.append(t)
            logger.info("Discord thread started.")

        if self.whatsapp:
            t = threading.Thread(
                target=lambda: self.whatsapp.start(port=WHATSAPP_PORT),
                name="whatsapp-thread",
                daemon=True,
            )
            t.start()
            self._threads.append(t)
            logger.info("WhatsApp thread started on port %d.", WHATSAPP_PORT)

        if self.telegram:
            logger.info("Starting Telegram polling (blocking)...")
            self.telegram.start()  # Blocking — keeps main thread alive
        else:
            # If no Telegram, just keep threads alive
            for t in self._threads:
                t.join()

    def broadcast(self, message: str) -> None:
        """Push a message to all connected platforms (best-effort)."""
        # WhatsApp requires explicit recipient numbers; skip broadcast
        logger.info("Broadcast (platform hooks not wired for outbound): %s", message[:80])
