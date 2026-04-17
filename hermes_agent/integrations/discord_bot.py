"""
Hermes Discord Bot — discord.py v2
Responds to: DMs, @mentions, !hermes prefix
"""
from __future__ import annotations

import logging

import discord
from discord.ext import commands

from hermes_agent.config.settings import (
    DISCORD_ALLOWED_CHANNEL_IDS,
    DISCORD_BOT_TOKEN,
)
from hermes_agent.core.world_commander import build_deployment_briefing, get_active_markets

logger = logging.getLogger(__name__)

EMBED_COLOR = 0x7C3AED  # Hermes purple


class HermesDiscord(commands.Bot):
    def __init__(self, hermes) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        intents.dm_messages = True
        super().__init__(command_prefix="!hermes ", intents=intents)
        self.hermes = hermes
        self._add_commands()

    # ── Auth ──────────────────────────────────────────────────────────────────

    def _is_allowed_channel(self, channel_id: int) -> bool:
        if not DISCORD_ALLOWED_CHANNEL_IDS or DISCORD_ALLOWED_CHANNEL_IDS == [""]:
            return True
        return str(channel_id) in DISCORD_ALLOWED_CHANNEL_IDS

    def _should_respond(self, message: discord.Message) -> bool:
        if message.author.bot:
            return False
        if isinstance(message.channel, discord.DMChannel):
            return True
        if self.user and self.user.mentioned_in(message):
            return True
        if not self._is_allowed_channel(message.channel.id):
            return False
        return True

    # ── Events ────────────────────────────────────────────────────────────────

    async def on_ready(self) -> None:
        await self.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name="6 continents | Hermes Active",
            )
        )
        logger.info(f"Hermes Discord online as {self.user} (ID: {self.user.id})")

    async def on_message(self, message: discord.Message) -> None:
        if not self._should_respond(message):
            return
        await self.process_commands(message)

        # If it's not a command, route to Claude supervisor
        ctx = await self.get_context(message)
        if ctx.valid:
            return

        async with message.channel.typing():
            response = await self.hermes.think(message.content, platform="discord")

        # Split long responses into chunks
        chunks = [response[i : i + 1900] for i in range(0, len(response), 1900)]
        for chunk in chunks:
            embed = discord.Embed(description=chunk, color=EMBED_COLOR)
            await message.channel.send(embed=embed)

    # ── Commands ──────────────────────────────────────────────────────────────

    def _add_commands(self) -> None:

        @self.command(name="status")
        async def status(ctx: commands.Context) -> None:
            s = self.hermes.get_status()
            embed = discord.Embed(title="HERMES STATUS", color=EMBED_COLOR)
            embed.add_field(name="Cycle", value=str(s["cycle"]), inline=True)
            embed.add_field(name="Profit", value=f"${s['profit']:.2f}", inline=True)
            embed.add_field(name="Continent", value=s["continent"], inline=True)
            embed.add_field(name="Messages", value=str(s["message_count"]), inline=True)
            embed.add_field(
                name="Last Intel", value=s["last_intel"][:500] or "—", inline=False
            )
            await ctx.send(embed=embed)

        @self.command(name="swarm")
        async def swarm(ctx: commands.Context) -> None:
            msg = await ctx.send("Running swarm cycle...")
            result = await self.hermes.run_swarm_async()
            last = result["messages"][-1][:800] if result["messages"] else "No output."
            embed = discord.Embed(
                title=f"Cycle {result['cycle']} Complete",
                description=f"```{last}```",
                color=0x10B981,
            )
            embed.add_field(name="Profit", value=f"${result['profit']:.2f}")
            embed.add_field(name="Continent", value=result["continent"])
            await msg.edit(content=None, embed=embed)

        @self.command(name="continent")
        async def continent(ctx: commands.Context) -> None:
            active = get_active_markets()
            briefing = build_deployment_briefing(active[0])
            embed = discord.Embed(
                title=f"Active: {', '.join(active)}",
                description=f"```{briefing[:1800]}```",
                color=EMBED_COLOR,
            )
            await ctx.send(embed=embed)

        @self.command(name="help")
        async def help_cmd(ctx: commands.Context) -> None:
            embed = discord.Embed(title="HERMES COMMANDS", color=EMBED_COLOR)
            embed.add_field(
                name="Prefix: `!hermes`",
                value=(
                    "`status` — Swarm profit & cycle\n"
                    "`swarm` — Run one swarm cycle\n"
                    "`continent` — Active market briefing\n"
                    "`help` — This menu"
                ),
                inline=False,
            )
            embed.add_field(
                name="Chat",
                value="@mention Hermes or DM to talk to the Claude Opus 4.7 supervisor.",
                inline=False,
            )
            await ctx.send(embed=embed)

    def start_bot(self) -> None:
        logger.info("Starting Discord bot.")
        self.run(DISCORD_BOT_TOKEN)
