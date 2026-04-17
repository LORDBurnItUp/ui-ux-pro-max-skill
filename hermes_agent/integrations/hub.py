"""
IntegrationHub v2 — manages all platform bots + LiveKit voice + Firebase dashboard
Telegram (main thread) | Discord + WhatsApp + LiveKit (background threads)
"""
from __future__ import annotations

import logging
import threading

from hermes_agent.config.settings import (
    DISCORD_BOT_TOKEN,
    FIREBASE_DB_URL,
    LIVEKIT_API_KEY,
    LIVEKIT_API_SECRET,
    LIVEKIT_URL,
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
            logger.info("Telegram initialized.")
        else:
            logger.warning("TELEGRAM_BOT_TOKEN missing — Telegram disabled.")

        if DISCORD_BOT_TOKEN:
            self.discord = HermesDiscord(self.hermes)
            logger.info("Discord initialized.")
        else:
            logger.warning("DISCORD_BOT_TOKEN missing — Discord disabled.")

        if TWILIO_ACCOUNT_SID:
            self.whatsapp = WhatsAppBot(self.hermes)
            logger.info("WhatsApp initialized.")
        else:
            logger.warning("TWILIO_ACCOUNT_SID missing — WhatsApp disabled.")

    def start_all(self) -> None:
        """Launch all integrations. Telegram blocks main thread; others run as daemons."""
        if self.discord:
            self._spawn(self.discord.start_bot, "discord")

        if self.whatsapp:
            self._spawn(lambda: self.whatsapp.start(port=WHATSAPP_PORT), "whatsapp")

        if LIVEKIT_URL and LIVEKIT_API_KEY:
            self._spawn(self._start_livekit, "livekit-voice")

        active = [t.name for t in self._threads]
        logger.info("Background threads started: %s", active)

        if self.telegram:
            logger.info("Starting Telegram (main thread)...")
            self.telegram.start()
        elif self._threads:
            for t in self._threads:
                t.join()
        else:
            logger.warning("No integrations active. Set at least TELEGRAM_BOT_TOKEN.")

    def _spawn(self, target, name: str) -> None:
        t = threading.Thread(target=target, name=name, daemon=True)
        t.start()
        self._threads.append(t)
        logger.info("Thread started: %s", name)

    def _start_livekit(self) -> None:
        try:
            from hermes_agent.integrations.livekit_voice import start_voice_center
            start_voice_center(self.hermes, LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET)
        except Exception as exc:
            logger.error("LiveKit thread error: %s", exc)
