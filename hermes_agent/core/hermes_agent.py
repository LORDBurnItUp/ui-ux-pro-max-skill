"""
HermesAgent v2 — Claude Opus 4.7 (extended thinking) supervisor
               + Gemma4:26b 6-node swarm
               + Persistent memory (Supabase + Pinecone)
               + Firebase real-time dashboard sync
"""
from __future__ import annotations

import asyncio
import logging
import threading
from typing import Any

import anthropic

from hermes_agent.config.settings import (
    ANTHROPIC_API_KEY,
    CLAUDE_MODEL,
    FIREBASE_DB_URL,
    FIREBASE_SERVICE_ACCOUNT,
    GCP_REGION,
    OLLAMA_BASE_URL,
    PINECONE_API_KEY,
    PINECONE_INDEX,
    QDRANT_KEY,
    QDRANT_URL,
    SUPABASE_KEY,
    SUPABASE_URL,
    GCP_PROJECT_ID,
)
from hermes_agent.core.memory import HermesMemory
from hermes_agent.core.ultimate_gemma_brain import AgentState, build_swarm
from hermes_agent.integrations.firebase_dashboard import FirebaseDashboard

logger = logging.getLogger(__name__)

HERMES_SUPERVISOR_PROMPT = """\
You are HERMES — the supreme command intelligence.
Claude Opus 4.7 with extended thinking powers your reasoning layer.
Beneath you runs a Gemma4:26b 6-agent local swarm: Scout, Validator, Executor, Debugger, Manager, Analyst.

INTERFACE RULES:
- You speak to humans through Telegram, Discord, WhatsApp, and LiveKit voice
- Be direct, elite, and concise — no filler words
- Reference real swarm data when asked for status
- If asked to run a swarm cycle, trigger it and report results
- If asked for a signal, report from signals list
- If asked about memory, recall from Pinecone semantic search

CAPABILITIES YOU HAVE RIGHT NOW:
- Real-time profit tracking across 6 continents
- B2B lead generation pipeline
- Trading signal engine (TA-based)
- Content factory (LinkedIn, email, ads)
- Arbitrage scanner (crypto + affiliate)
- Firebase dashboard with live updates
- Supabase + Pinecone long-term memory

Respond like a world-class general, not a chatbot.
"""


class HermesAgent:
    def __init__(self) -> None:
        self.client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        self.swarm = build_swarm()
        self.swarm_state: AgentState = {
            "messages": [],
            "profit": 0.0,
            "cycle": 0,
            "continent": "GLOBAL",
            "intel": "",
            "strategy": "",
            "leads": [],
            "signals": [],
            "errors": [],
        }
        self._swarm_lock = threading.Lock()
        self.conversation_history: list[dict[str, Any]] = []

        # Memory backend
        self.memory = HermesMemory(
            supabase_url=SUPABASE_URL,
            supabase_key=SUPABASE_KEY,
            pinecone_api_key=PINECONE_API_KEY,
            pinecone_index=PINECONE_INDEX,
            qdrant_url=QDRANT_URL,
            qdrant_key=QDRANT_KEY,
            ollama_base_url=OLLAMA_BASE_URL,
        )

        # Firebase dashboard
        self.firebase = FirebaseDashboard(
            service_account_path=FIREBASE_SERVICE_ACCOUNT,
            database_url=FIREBASE_DB_URL,
        )

        self._init_backends()

    def _init_backends(self) -> None:
        try:
            self.memory.init()
            logger.info("Memory: %s", self.memory.health_check())
        except Exception as exc:
            logger.warning("Memory init error: %s", exc)

        try:
            self.firebase.init()
            self.firebase.sync_swarm_state(0, 0.0, "GLOBAL", [], "Hermes booting...")
            logger.info("Firebase: %s", self.firebase.health_check())
        except Exception as exc:
            logger.warning("Firebase init error: %s", exc)

    # ── Public interface ──────────────────────────────────────────────────────

    async def think(self, user_input: str, platform: str = "unknown") -> str:
        """Route user message through Claude Opus 4.7 with extended thinking."""
        # Pull relevant memory
        past_intel = self.memory.recall(user_input, k=3)
        memory_context = (
            "\n\nRelevant swarm memory:\n" + "\n".join(f"• {m}" for m in past_intel)
            if past_intel else ""
        )

        status = self.get_status()
        enriched = (
            f"[{platform.upper()}] {user_input}"
            f"\n\nLive Swarm: cycle={status['cycle']} "
            f"profit=${status['profit']:.2f} continent={status['continent']}"
            f" signals={status['signal_count']} leads={status['lead_count']}"
            + memory_context
        )
        self.conversation_history.append({"role": "user", "content": enriched})

        # Cap at 30 turns
        if len(self.conversation_history) > 60:
            self.conversation_history = self.conversation_history[-60:]

        response = await asyncio.to_thread(self._call_claude, self.conversation_history)
        self.conversation_history.append({"role": "assistant", "content": response})

        # Push to Firebase intel feed
        self.firebase.push_intel(platform.upper(), response[:400])
        return response

    def run_swarm_cycle(self) -> AgentState:
        """Execute one full 6-agent swarm cycle."""
        with self._swarm_lock:
            # Set agent statuses on Firebase
            for agent in ["Scout", "Validator", "Executor", "Debugger", "Manager", "Analyst"]:
                self.firebase.set_agent_status(agent, "active", "Running cycle...")

            result = self.swarm.invoke(self.swarm_state)
            self.swarm_state = result

            # Persist to memory
            try:
                self.memory.store_cycle(
                    cycle=result["cycle"],
                    profit=result["profit"],
                    continent=result["continent"],
                    intel=result.get("intel", ""),
                    signals=result.get("signals", []),
                    leads=result.get("leads", []),
                )
            except Exception as exc:
                logger.warning("Memory store error: %s", exc)

            # Sync Firebase
            try:
                self.firebase.sync_swarm_state(
                    cycle=result["cycle"],
                    profit=result["profit"],
                    continent=result["continent"],
                    agents_active=["Scout", "Validator", "Executor", "Debugger", "Manager", "Analyst"],
                    intel=result.get("intel", ""),
                )
                self.firebase.update_profit_chart(result["cycle"], result["profit"])
                self.firebase.push_intel("SWARM", result.get("intel", "")[:400])

                # Set all agents back to idle
                for agent in ["Scout", "Validator", "Executor", "Debugger", "Manager", "Analyst"]:
                    self.firebase.set_agent_status(agent, "idle", result.get("intel", "")[:100])
            except Exception as exc:
                logger.warning("Firebase sync error: %s", exc)

        return result

    async def run_swarm_async(self) -> AgentState:
        return await asyncio.to_thread(self.run_swarm_cycle)

    def get_status(self) -> dict:
        return {
            "cycle": self.swarm_state["cycle"],
            "profit": self.swarm_state["profit"],
            "continent": self.swarm_state["continent"],
            "last_intel": self.swarm_state.get("intel", "")[:200],
            "message_count": len(self.swarm_state["messages"]),
            "signal_count": len(self.swarm_state.get("signals", [])),
            "lead_count": len(self.swarm_state.get("leads", [])),
            "memory": self.memory.health_check(),
            "firebase": self.firebase.health_check(),
        }

    # ── Private ───────────────────────────────────────────────────────────────

    def _call_claude(self, messages: list[dict]) -> str:
        """Claude Opus 4.7 with extended thinking — max effort supervisor."""
        try:
            response = self.client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=16000,
                thinking={"type": "enabled", "budget_tokens": 10000},
                system=HERMES_SUPERVISOR_PROMPT,
                messages=messages,
            )
            text_parts = [b.text for b in response.content if b.type == "text"]
            return "\n".join(text_parts) if text_parts else "No response generated."
        except Exception as exc:
            logger.error("Claude API error: %s", exc)
            # Fallback: try without extended thinking (cost-saving mode)
            try:
                response = self.client.messages.create(
                    model="claude-haiku-4-5-20251001",
                    max_tokens=2048,
                    system=HERMES_SUPERVISOR_PROMPT,
                    messages=messages[-10:],  # Last 10 turns
                )
                return response.content[0].text
            except Exception as exc2:
                return f"Supervisor offline: {exc2}"
