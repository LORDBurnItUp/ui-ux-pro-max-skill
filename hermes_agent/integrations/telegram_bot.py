"""
Hermes Telegram Bot — python-telegram-bot v20+
Commands: /start /status /swarm /continent /help
"""
from __future__ import annotations

import logging

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from hermes_agent.config.settings import TELEGRAM_ALLOWED_USERS, TELEGRAM_BOT_TOKEN
from hermes_agent.core.world_commander import build_deployment_briefing, get_active_markets

logger = logging.getLogger(__name__)


class TelegramBot:
    def __init__(self, hermes) -> None:
        self.hermes = hermes
        self.app = (
            Application.builder()
            .token(TELEGRAM_BOT_TOKEN)
            .build()
        )
        self._register_handlers()

    # ── Auth ──────────────────────────────────────────────────────────────────

    def _is_authorized(self, update: Update) -> bool:
        if not TELEGRAM_ALLOWED_USERS or TELEGRAM_ALLOWED_USERS == [""]:
            return True
        return str(update.effective_user.id) in TELEGRAM_ALLOWED_USERS

    # ── Handlers ──────────────────────────────────────────────────────────────

    async def cmd_start(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._is_authorized(update):
            await update.message.reply_text("⛔ Unauthorized.")
            return
        await update.message.reply_text(
            "⚡ *HERMES AGENT ONLINE*\n\n"
            "Gemma4:26b swarm active. Claude Opus 4.7 supervisor ready.\n\n"
            "Commands:\n"
            "/status — Swarm status\n"
            "/swarm — Run one swarm cycle\n"
            "/continent — Active markets\n"
            "/help — All commands\n\n"
            "Or just send a message to talk to Hermes.",
            parse_mode=ParseMode.MARKDOWN,
        )

    async def cmd_status(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._is_authorized(update):
            return
        status = self.hermes.get_status()
        text = (
            f"📊 *HERMES STATUS*\n\n"
            f"Cycle: `{status['cycle']}`\n"
            f"Profit: `${status['profit']:.2f}`\n"
            f"Continent: `{status['continent']}`\n"
            f"Messages: `{status['message_count']}`\n\n"
            f"Last Intel:\n_{status['last_intel'][:300]}_"
        )
        await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)

    async def cmd_swarm(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._is_authorized(update):
            return
        await update.message.reply_text("🔄 Running swarm cycle...")
        result = await self.hermes.run_swarm_async()
        last = result["messages"][-1][:500] if result["messages"] else "No output."
        await update.message.reply_text(
            f"✅ Cycle {result['cycle']} complete\n"
            f"Profit: ${result['profit']:.2f}\n\n"
            f"```\n{last}\n```",
            parse_mode=ParseMode.MARKDOWN,
        )

    async def cmd_continent(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._is_authorized(update):
            return
        active = get_active_markets()
        briefing = build_deployment_briefing(active[0])
        await update.message.reply_text(
            f"🌍 *Active Markets:* {', '.join(active)}\n\n```\n{briefing}\n```",
            parse_mode=ParseMode.MARKDOWN,
        )

    async def cmd_help(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        await update.message.reply_text(
            "🛸 *HERMES COMMANDS*\n\n"
            "/start — Initialize Hermes\n"
            "/status — View swarm profit & cycle\n"
            "/swarm — Trigger one swarm cycle\n"
            "/continent — Active market briefing\n"
            "/help — This menu\n\n"
            "Send any text message to invoke Claude Opus 4.7 supervisor.",
            parse_mode=ParseMode.MARKDOWN,
        )

    async def handle_message(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._is_authorized(update):
            await update.message.reply_text("⛔ Unauthorized.")
            return
        await update.message.chat.send_action("typing")
        response = await self.hermes.think(update.message.text, platform="telegram")
        # Telegram max message length is 4096
        for i in range(0, len(response), 4000):
            await update.message.reply_text(response[i : i + 4000])

    # ── Registration ──────────────────────────────────────────────────────────

    def _register_handlers(self) -> None:
        self.app.add_handler(CommandHandler("start", self.cmd_start))
        self.app.add_handler(CommandHandler("status", self.cmd_status))
        self.app.add_handler(CommandHandler("swarm", self.cmd_swarm))
        self.app.add_handler(CommandHandler("continent", self.cmd_continent))
        self.app.add_handler(CommandHandler("help", self.cmd_help))
        self.app.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message)
        )

    def start(self) -> None:
        logger.info("Telegram bot polling started.")
        self.app.run_polling(drop_pending_updates=True)
