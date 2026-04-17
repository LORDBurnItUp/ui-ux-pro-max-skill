"""
Hermes LiveKit Voice Call Center
Lets you speak to the swarm via voice — Hermes listens, thinks, and talks back.
Uses LiveKit Agents SDK with Whisper STT + Ollama/Claude LLM + TTS.

Setup:
  1. Create a LiveKit Cloud project at livekit.io
  2. Set LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET in .env
  3. Run: python -m hermes_agent.integrations.livekit_voice

Connect via:
  - LiveKit web demo: https://meet.livekit.io
  - LiveKit mobile SDK (iOS/Android)
  - Any SIP/WebRTC client
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

logger = logging.getLogger(__name__)


# ─── Hermes Voice Agent ────────────────────────────────────────────────────────

VOICE_SYSTEM_PROMPT = """\
You are HERMES, an elite AI agent speaking via voice.
Keep all responses concise (under 3 sentences) since this is a voice interface.
You have access to a 6-agent swarm running Gemma4:26b locally.
When asked for status, report profit, cycle, and continent.
When asked for analysis, give a sharp, direct insight.
Never ramble. Every word costs compute.
"""


class HermesVoiceCenter:
    """LiveKit-based voice interface for the Hermes swarm."""

    def __init__(self, hermes_agent: Any) -> None:
        self.hermes = hermes_agent
        self._available = self._check_sdk()

    def _check_sdk(self) -> bool:
        try:
            import livekit  # noqa: F401
            return True
        except ImportError:
            logger.warning(
                "livekit-agents not installed. Run: pip install livekit-agents livekit-plugins-openai livekit-plugins-silero"
            )
            return False

    def start(self, url: str, api_key: str, api_secret: str) -> None:
        if not self._available:
            logger.error("LiveKit SDK unavailable — voice center disabled.")
            return
        try:
            from livekit.agents import WorkerOptions, cli
            from livekit.agents import AutoSubscribe, JobContext

            async def entrypoint(ctx: JobContext) -> None:
                await self._voice_session(ctx)

            opts = WorkerOptions(
                entrypoint_fnc=entrypoint,
                ws_url=url,
                api_key=api_key,
                api_secret=api_secret,
            )
            cli.run_app(opts)
        except Exception as exc:
            logger.error("LiveKit start error: %s", exc)

    async def _voice_session(self, ctx: Any) -> None:
        try:
            from livekit.agents import AutoSubscribe
            from livekit.agents.voice_assistant import VoiceAssistant
            from livekit.agents import llm as agents_llm
            from livekit.plugins import openai as lk_openai
            from livekit.plugins import silero

            await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)

            # Build chat context with Hermes status injected
            status = self.hermes.get_status() if self.hermes else {}
            initial_ctx = agents_llm.ChatContext().append(
                role="system",
                text=(
                    VOICE_SYSTEM_PROMPT
                    + f"\nCurrent swarm: cycle={status.get('cycle',0)} "
                    + f"profit=${status.get('profit',0):.2f} "
                    + f"continent={status.get('continent','GLOBAL')}"
                ),
            )

            # Use OpenAI Whisper for STT, TTS
            # LLM proxied through Hermes (Claude Opus 4.7 supervisor)
            assistant = VoiceAssistant(
                vad=silero.VAD.load(),
                stt=lk_openai.STT(model="whisper-1"),
                llm=HermesLLMPlugin(self.hermes),
                tts=lk_openai.TTS(voice="nova"),
                chat_ctx=initial_ctx,
            )
            assistant.start(ctx.room)
            await asyncio.sleep(float("inf"))

        except Exception as exc:
            logger.error("Voice session error: %s", exc)


# ─── LLM Plugin adapter (routes to HermesAgent.think) ────────────────────────

class HermesLLMPlugin:
    """Adapter that makes HermesAgent compatible with LiveKit's LLM interface."""

    def __init__(self, hermes: Any) -> None:
        self.hermes = hermes

    async def chat(self, chat_ctx: Any, **kwargs: Any) -> Any:
        try:
            from livekit.agents.llm import ChatChunk, ChoiceDelta, Choice

            # Extract last user message
            last_msg = ""
            for msg in reversed(chat_ctx.messages):
                if msg.role == "user":
                    last_msg = str(msg.content)
                    break

            response = await self.hermes.think(last_msg, platform="voice")

            # Yield as streaming chunks for LiveKit
            async def _stream():
                chunk_size = 30
                for i in range(0, len(response), chunk_size):
                    yield ChatChunk(
                        choices=[Choice(delta=ChoiceDelta(role="assistant", content=response[i:i+chunk_size]))]
                    )
            return _stream()
        except Exception as exc:
            logger.error("HermesLLMPlugin error: %s", exc)

            async def _err_stream():
                from livekit.agents.llm import ChatChunk, ChoiceDelta, Choice
                yield ChatChunk(choices=[Choice(delta=ChoiceDelta(role="assistant", content="Hermes encountered an error."))])
            return _err_stream()


# ─── Standalone runner ────────────────────────────────────────────────────────

def start_voice_center(hermes: Any, url: str, api_key: str, api_secret: str) -> None:
    center = HermesVoiceCenter(hermes)
    center.start(url=url, api_key=api_key, api_secret=api_secret)
