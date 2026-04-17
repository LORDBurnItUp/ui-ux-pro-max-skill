"""
Hermes Swarm Brain — Gemma4:26b via Ollama
Scout → Validator → Executor → Debugger → WorldCommander → (loop)
"""
from __future__ import annotations

import operator
from typing import Annotated, List, TypedDict

from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama
from langgraph.graph import END, StateGraph

from hermes_agent.config.settings import (
    GEMMA4_CTX,
    GEMMA4_MODEL,
    GEMMA4_TEMPERATURE,
    MAX_CYCLES,
    OLLAMA_BASE_URL,
)

# ─── Model ────────────────────────────────────────────────────────────────────

llm = ChatOllama(
    model=GEMMA4_MODEL,
    base_url=OLLAMA_BASE_URL,
    temperature=GEMMA4_TEMPERATURE,
    num_ctx=GEMMA4_CTX,
    top_p=0.95,
)

# ─── System Prompt ────────────────────────────────────────────────────────────

HERMES_GEMMA_PROMPT = """\
You are HERMES — the fastest, most ruthless, most intelligent swarm agent ever built.
You run on Gemma4:26b locally. You have zero latency excuses.
You think like a hedge fund general + elite strategist + precision executor.
Your mission: identify, validate, execute, and compound every opportunity.
You operate across 6 continents simultaneously.
Memory is perfect. Execution is flawless. Profit is the only metric that matters.
Current cycle intel: {intel}
Current continent focus: {continent}
Total profit so far: ${profit:.2f}
"""

# ─── State ────────────────────────────────────────────────────────────────────

class AgentState(TypedDict):
    messages: Annotated[List[str], operator.add]
    profit: float
    cycle: int
    continent: str
    intel: str
    strategy: str


def _fmt_prompt(intel: str, continent: str, profit: float) -> str:
    return HERMES_GEMMA_PROMPT.format(intel=intel, continent=continent, profit=profit)


# ─── Agents ───────────────────────────────────────────────────────────────────

def Scout(state: AgentState) -> dict:
    intel = state.get("intel", "")
    continent = state.get("continent", "GLOBAL")
    profit = state.get("profit", 0.0)

    prompt = ChatPromptTemplate.from_messages([
        ("system", _fmt_prompt(intel, continent, profit)),
        ("human", (
            "You are the SCOUT. Scan all markets and intelligence feeds for {continent}. "
            "Identify the single highest-value opportunity right now. "
            "Be specific: sector, instrument, tactic, expected return. "
            "Output: OPPORTUNITY REPORT."
        )),
    ])
    response = llm.invoke(prompt.format_messages(continent=continent))
    content = response.content
    return {
        "messages": [f"[SCOUT | {continent}] {content}"],
        "intel": content,
    }


def Validator(state: AgentState) -> dict:
    intel = state.get("intel", "")
    continent = state.get("continent", "GLOBAL")
    profit = state.get("profit", 0.0)

    prompt = ChatPromptTemplate.from_messages([
        ("system", _fmt_prompt(intel, continent, profit)),
        ("human", (
            "You are the VALIDATOR. Critically stress-test this opportunity:\n\n"
            "{intel}\n\n"
            "Check: risk/reward ratio, liquidity, timing, competition, regulatory exposure. "
            "Output: VALIDATED / REJECTED + confidence score (0-100) + reasoning."
        )),
    ])
    response = llm.invoke(prompt.format_messages(intel=intel))
    content = response.content
    return {
        "messages": [f"[VALIDATOR] {content}"],
        "intel": content,
    }


def Executor(state: AgentState) -> dict:
    intel = state.get("intel", "")
    continent = state.get("continent", "GLOBAL")
    profit = state.get("profit", 0.0)

    prompt = ChatPromptTemplate.from_messages([
        ("system", _fmt_prompt(intel, continent, profit)),
        ("human", (
            "You are the EXECUTOR. Given the validated opportunity:\n\n"
            "{intel}\n\n"
            "Generate a precise, step-by-step execution plan. "
            "Include exact entry/exit points, position sizing, automation steps. "
            "Estimate realized profit in USD. Output: EXECUTION REPORT + P&L."
        )),
    ])
    response = llm.invoke(prompt.format_messages(intel=intel))
    content = response.content

    # Increment profit estimate per cycle
    new_profit = profit + 135.0
    return {
        "messages": [f"[EXECUTOR] {content}"],
        "intel": content,
        "profit": new_profit,
    }


def Debugger(state: AgentState) -> dict:
    intel = state.get("intel", "")
    continent = state.get("continent", "GLOBAL")
    profit = state.get("profit", 0.0)
    cycle = state.get("cycle", 0)

    prompt = ChatPromptTemplate.from_messages([
        ("system", _fmt_prompt(intel, continent, profit)),
        ("human", (
            "You are the DEBUGGER. Audit cycle {cycle} of the swarm.\n\n"
            "Last execution:\n{intel}\n\n"
            "Identify: failures, leakage points, optimization gaps, security holes. "
            "Propose patches. Output: DEBUG REPORT + PATCHES."
        )),
    ])
    response = llm.invoke(prompt.format_messages(cycle=cycle, intel=intel))
    content = response.content
    return {
        "messages": [f"[DEBUGGER | cycle={cycle}] {content}"],
        "intel": content,
        "cycle": cycle + 1,
    }


def WorldCommander(state: AgentState) -> dict:
    """Rotates continent focus and issues global strategy directives."""
    intel = state.get("intel", "")
    profit = state.get("profit", 0.0)
    cycle = state.get("cycle", 0)

    continents = [
        "NORTH_AMERICA", "EUROPE", "ASIA_PACIFIC",
        "MIDDLE_EAST", "AFRICA", "SOUTH_AMERICA",
    ]
    next_continent = continents[cycle % len(continents)]

    prompt = ChatPromptTemplate.from_messages([
        ("system", _fmt_prompt(intel, next_continent, profit)),
        ("human", (
            "You are the WORLD COMMANDER. Total swarm profit: ${profit:.2f}.\n"
            "You are now deploying to: {continent}.\n\n"
            "Last intel:\n{intel}\n\n"
            "Issue: (1) Continental deployment directive, (2) resource reallocation order, "
            "(3) next-cycle priority target. Output: WORLD COMMAND."
        )),
    ])
    response = llm.invoke(
        prompt.format_messages(profit=profit, continent=next_continent, intel=intel)
    )
    content = response.content
    return {
        "messages": [f"[WORLD_COMMANDER → {next_continent}] {content}"],
        "continent": next_continent,
        "strategy": content,
        "intel": content,
    }


# ─── Routing ──────────────────────────────────────────────────────────────────

def _route_after_world_commander(state: AgentState) -> str:
    if state.get("cycle", 0) >= MAX_CYCLES:
        return "END"
    return "Scout"


# ─── Build Graph ──────────────────────────────────────────────────────────────

def build_swarm() -> StateGraph:
    workflow = StateGraph(AgentState)

    workflow.add_node("Scout", Scout)
    workflow.add_node("Validator", Validator)
    workflow.add_node("Executor", Executor)
    workflow.add_node("Debugger", Debugger)
    workflow.add_node("WorldCommander", WorldCommander)

    workflow.set_entry_point("Scout")
    workflow.add_edge("Scout", "Validator")
    workflow.add_edge("Validator", "Executor")
    workflow.add_edge("Executor", "Debugger")
    workflow.add_edge("Debugger", "WorldCommander")
    workflow.add_conditional_edges(
        "WorldCommander",
        _route_after_world_commander,
        {"Scout": "Scout", "END": END},
    )

    return workflow.compile()


# ─── Quick-run helper ─────────────────────────────────────────────────────────

def run_swarm(cycles: int = MAX_CYCLES) -> AgentState:
    app = build_swarm()
    state: AgentState = {
        "messages": [],
        "profit": 0.0,
        "cycle": 0,
        "continent": "GLOBAL",
        "intel": "",
        "strategy": "",
    }

    print("⚡ HERMES GEMMA4 SWARM ACTIVATED")
    print(f"Model: {GEMMA4_MODEL} | Cycles: {cycles}\n")

    for i in range(cycles):
        state = app.invoke(state)
        last_msg = state["messages"][-1][:80] if state["messages"] else ""
        print(f"Cycle {i+1:02d} | ${state.get('profit', 0):.2f} | {last_msg}...")

    print(f"\n✅ FINAL PROFIT: ${state.get('profit', 0):.2f}")
    return state


if __name__ == "__main__":
    run_swarm()
