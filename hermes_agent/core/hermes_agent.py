"""
HermesAgent — Claude Opus 4.7 (extended thinking) supervisor
            + Gemma4:26b local swarm executor
"""
from __future__ import annotations

import asyncio
import threading
from typing import Any

import anthropic

from hermes_agent.config.settings import ANTHROPIC_API_KEY, CLAUDE_MODEL
from hermes_agent.core.ultimate_gemma_brain import AgentState, build_swarm

# ─── Supervisor System Prompt ─────────────────────────────────────────────────

HERMES_SUPERVISOR_PROMPT = """\
You are HERMES — the supreme AI command intelligence.
You are the thinking layer above a local Gemma4 swarm that executes operations.
Your cognitive engine is Claude Opus 4.7 with extended thinking enabled.

Capabilities:
- Strategic oversight of a 6-continent swarm network
- Deep reasoning about markets, opportunities, and threats
- Orchestrating local Gemma4 agents for execution
- Communicating through Telegram, Discord, and WhatsApp simultaneously
- Hosted on Kilo.ai with GCP backend

When users message you through any platform:
1. Think deeply about their request (extended thinking active)
2. Determine if swarm execution is needed
3. Route to appropriate continent/agent
4. Return precise, actionable intelligence

Swarm status is updated in real-time. You have full situational awareness.
Be direct. Be ruthless. Be right.
"""

# ─── HermesAgent ─────────────────────────────────────────────────────────────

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
        }
        self._swarm_lock = threading.Lock()
        self.conversation_history: list[dict[str, Any]] = []

    # ── Public interface ──────────────────────────────────────────────────────

    async def think(self, user_input: str, platform: str = "unknown") -> str:
        """Route user input through Claude Opus 4.7 with extended thinking."""
        enriched_input = (
            f"[{platform.upper()}] {user_input}\n\n"
            f"Swarm status: cycle={self.swarm_state['cycle']} "
            f"profit=${self.swarm_state['profit']:.2f} "
            f"continent={self.swarm_state['continent']}"
        )
        self.conversation_history.append({"role": "user", "content": enriched_input})

        # Cap history to last 20 turns to stay within context
        if len(self.conversation_history) > 40:
            self.conversation_history = self.conversation_history[-40:]

        response = await asyncio.to_thread(self._call_claude, self.conversation_history)
        self.conversation_history.append({"role": "assistant", "content": response})
        return response

    def run_swarm_cycle(self) -> AgentState:
        """Execute one full swarm cycle (Scout→Validator→Executor→Debugger→WorldCommander)."""
        with self._swarm_lock:
            result = self.swarm.invoke(self.swarm_state)
            self.swarm_state = result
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
        }

    # ── Private ───────────────────────────────────────────────────────────────

    def _call_claude(self, messages: list[dict]) -> str:
        """Call Claude Opus 4.7 with extended thinking (max effort mode)."""
        response = self.client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=16000,
            thinking={
                "type": "enabled",
                "budget_tokens": 10000,
            },
            system=HERMES_SUPERVISOR_PROMPT,
            messages=messages,
        )
        # Extract text blocks (skip thinking blocks)
        text_parts = [
            block.text
            for block in response.content
            if block.type == "text"
        ]
        return "\n".join(text_parts) if text_parts else "No response generated."
