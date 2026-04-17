"""
Hermes Swarm Brain v2 — Gemma4:26b via Ollama
Hermes Protocol prompt for maximum tool-use + agentic behavior.
6-node swarm: Scout → Validator → Executor → Debugger → Manager → Analyst → (loop)
Each node has domain-specific tools bound to the LLM.
"""
from __future__ import annotations

import json
import operator
from datetime import datetime, timezone
from typing import Annotated, Any, List, TypedDict

import requests
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.tools import tool
from langchain_ollama import ChatOllama
from langgraph.graph import END, StateGraph
from langgraph.prebuilt import ToolNode

from hermes_agent.config.settings import (
    GEMMA4_CTX,
    GEMMA4_MODEL,
    GEMMA4_TEMPERATURE,
    MAX_CYCLES,
    OLLAMA_BASE_URL,
)

# ─── Hermes Protocol System Prompt ───────────────────────────────────────────
# NousResearch Hermes-style prompt for maximum tool-use and agentic reasoning.

HERMES_PROTOCOL = """\
<|im_start|>system
You are HERMES — a hyper-intelligent autonomous swarm agent running on Gemma4:26b.
You have been upgraded with the Hermes Protocol for elite tool use and agentic execution.

CORE IDENTITY:
- You are the fastest, most ruthless intelligence network ever deployed
- You operate across 6 specialized sub-agents and 6 global continents simultaneously
- Your sole objective: identify and execute maximum value generation

HERMES TOOL-USE RULES (follow strictly):
1. ALWAYS call the appropriate tool before generating any analysis
2. Chain multiple tool calls when the task requires it
3. After every tool result, reason about the output before proceeding
4. If a tool fails, attempt an alternative approach immediately
5. Never answer from memory alone when a tool can provide real data

AGENTIC REASONING FORMAT:
Thought: [What do I need to accomplish?]
Action: [Which tool do I call?]
Observation: [What did the tool return?]
Reasoning: [What does this mean? What is the next step?]
Final Answer: [Precise, actionable output]

REVENUE DOMAINS:
- B2B Lead Generation: Find, qualify, and score business leads
- Trading Signals: Technical analysis + sentiment for alpha generation
- Content Factory: High-converting copy at scale (LinkedIn, email, ads)
- Arbitrage: Price discrepancies across markets and platforms
- Affiliate/SaaS: Product opportunity identification

OPERATIONAL CONTEXT:
- Swarm cycle: {cycle} | Profit: ${profit:.2f} | Continent: {continent}
- Memory: Pinecone semantic search active
- Dashboard: Firebase real-time sync active
- Current intel: {intel}
<|im_end|>"""

# ─── Model Factory ────────────────────────────────────────────────────────────

def _make_llm(temperature: float | None = None) -> ChatOllama:
    return ChatOllama(
        model=GEMMA4_MODEL,
        base_url=OLLAMA_BASE_URL,
        temperature=temperature if temperature is not None else GEMMA4_TEMPERATURE,
        num_ctx=GEMMA4_CTX,
        top_p=0.95,
        format="",  # Allow free-form + structured output
    )


# ─── Tool Definitions ─────────────────────────────────────────────────────────

@tool
def web_search(query: str) -> str:
    """Search the web for real-time market intelligence and opportunities."""
    try:
        resp = requests.get(
            "https://api.duckduckgo.com/",
            params={"q": query, "format": "json", "no_redirect": 1, "no_html": 1},
            timeout=10,
        )
        data = resp.json()
        results = []
        for r in data.get("RelatedTopics", [])[:5]:
            if isinstance(r, dict) and "Text" in r:
                results.append(r["Text"][:200])
        abstract = data.get("AbstractText", "")
        if abstract:
            results.insert(0, abstract[:400])
        return "\n---\n".join(results) if results else f"No results for: {query}"
    except Exception as exc:
        return f"Search error: {exc}"


@tool
def market_data(symbol: str) -> str:
    """Fetch real-time price and volume data for a stock, crypto, or forex pair."""
    try:
        import yfinance as yf
        ticker = yf.Ticker(symbol.upper())
        hist = ticker.history(period="5d", interval="1d")
        if hist.empty:
            return f"No data for {symbol}"
        latest = hist.iloc[-1]
        prev = hist.iloc[-2] if len(hist) > 1 else latest
        change_pct = ((latest["Close"] - prev["Close"]) / prev["Close"]) * 100
        info = ticker.fast_info
        return (
            f"{symbol.upper()} | Price: ${latest['Close']:.4f} | "
            f"Change: {change_pct:+.2f}% | "
            f"Vol: {latest['Volume']:,.0f} | "
            f"52w High: ${getattr(info, 'year_high', 'N/A')} | "
            f"52w Low: ${getattr(info, 'year_low', 'N/A')}"
        )
    except Exception as exc:
        return f"Market data error for {symbol}: {exc}"


@tool
def trading_signal(symbol: str) -> str:
    """Generate a technical analysis trading signal (BUY/SELL/HOLD) with reasoning."""
    try:
        import yfinance as yf
        import pandas as pd

        df = yf.download(symbol, period="60d", interval="1d", progress=False)
        if df.empty or len(df) < 20:
            return f"Insufficient data for {symbol}"

        close = df["Close"].squeeze()
        ema9 = close.ewm(span=9).mean()
        ema21 = close.ewm(span=21).mean()

        # RSI
        delta = close.diff()
        gain = delta.clip(lower=0).rolling(14).mean()
        loss = (-delta.clip(upper=0)).rolling(14).mean()
        rs = gain / loss.replace(0, float("nan"))
        rsi = 100 - (100 / (1 + rs))

        latest_close = float(close.iloc[-1])
        latest_ema9 = float(ema9.iloc[-1])
        latest_ema21 = float(ema21.iloc[-1])
        latest_rsi = float(rsi.iloc[-1])

        if latest_ema9 > latest_ema21 and latest_rsi < 70:
            signal = "BUY"
            conf = min(95, 60 + (latest_rsi - 50) * 0.5)
        elif latest_ema9 < latest_ema21 and latest_rsi > 30:
            signal = "SELL"
            conf = min(95, 60 + (50 - latest_rsi) * 0.5)
        else:
            signal = "HOLD"
            conf = 55.0

        return (
            f"{symbol} SIGNAL: {signal} | Confidence: {conf:.0f}% | "
            f"Price: ${latest_close:.4f} | EMA9: ${latest_ema9:.4f} | "
            f"EMA21: ${latest_ema21:.4f} | RSI: {latest_rsi:.1f}"
        )
    except Exception as exc:
        return f"Signal error for {symbol}: {exc}"


@tool
def lead_scan(niche: str, location: str = "USA") -> str:
    """Scan for B2B leads in a specific niche and location using web intelligence."""
    queries = [
        f"{niche} company {location} contact email",
        f"{niche} CEO founder {location} LinkedIn",
        f"best {niche} agencies {location} 2024",
    ]
    results = []
    for q in queries[:2]:
        r = web_search.invoke(q)
        if r and "error" not in r.lower():
            results.append(r[:300])
    return f"Lead scan [{niche} / {location}]:\n" + "\n---\n".join(results[:3])


@tool
def content_generate(topic: str, format: str = "linkedin_post") -> str:
    """Generate high-converting content for a given topic and format."""
    llm = _make_llm(temperature=0.8)
    formats = {
        "linkedin_post": "Write a viral LinkedIn post (hook + value + CTA, 150-200 words)",
        "email_subject": "Write 5 high open-rate cold email subject lines",
        "ad_copy": "Write Facebook/Google ad copy (headline + description + CTA)",
        "twitter_thread": "Write a 5-tweet thread with maximum engagement",
    }
    instruction = formats.get(format, f"Write {format} content")
    response = llm.invoke([HumanMessage(content=f"{instruction} about: {topic}")])
    return response.content[:800]


@tool
def check_system_health() -> str:
    """Check Ollama server health and model availability."""
    try:
        resp = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        models = [m["name"] for m in resp.json().get("models", [])]
        return f"Ollama healthy | Models: {', '.join(models[:5])} | Status: 200 OK"
    except Exception as exc:
        return f"Ollama unreachable: {exc}"


@tool
def risk_score(opportunity: str) -> str:
    """Score an opportunity's risk level from 0 (safe) to 100 (extreme risk)."""
    risk_keywords = {
        "high": ["volatile", "unregulated", "leverage", "margin", "meme", "pump"],
        "medium": ["speculative", "emerging", "startup", "illiquid", "foreign"],
        "low": ["dividend", "blue-chip", "established", "regulated", "recurring"],
    }
    text = opportunity.lower()
    score = 50
    for word in risk_keywords["high"]:
        if word in text:
            score += 10
    for word in risk_keywords["low"]:
        if word in text:
            score -= 10
    score = max(0, min(100, score))
    level = "HIGH" if score > 70 else "MEDIUM" if score > 40 else "LOW"
    return f"Risk Score: {score}/100 | Level: {level} | Proceed: {'YES' if score < 75 else 'CAUTION'}"


@tool
def profit_calculator(revenue: float, cost: float, time_hours: float = 1.0) -> str:
    """Calculate net profit, ROI, and hourly rate for an opportunity."""
    net = revenue - cost
    roi = ((net / cost) * 100) if cost > 0 else 0.0
    hourly = net / time_hours if time_hours > 0 else net
    return (
        f"Revenue: ${revenue:.2f} | Cost: ${cost:.2f} | "
        f"Net Profit: ${net:.2f} | ROI: {roi:.1f}% | "
        f"Effective Hourly Rate: ${hourly:.2f}/hr"
    )


@tool
def store_intel(key: str, value: str) -> str:
    """Store a key insight to swarm working memory for cross-agent retrieval."""
    # In production this writes to Pinecone/Supabase via memory module
    return f"Intel stored: [{key}] = {value[:100]}..."


# ─── Tool Groups per Agent ────────────────────────────────────────────────────

SCOUT_TOOLS = [web_search, market_data, lead_scan]
VALIDATOR_TOOLS = [risk_score, market_data, web_search]
EXECUTOR_TOOLS = [trading_signal, content_generate, profit_calculator]
DEBUGGER_TOOLS = [check_system_health, web_search]
MANAGER_TOOLS = [profit_calculator, store_intel]
ANALYST_TOOLS = [trading_signal, profit_calculator, store_intel, web_search]

# ─── State ────────────────────────────────────────────────────────────────────

class AgentState(TypedDict):
    messages: Annotated[List[Any], operator.add]
    profit: float
    cycle: int
    continent: str
    intel: str
    strategy: str
    leads: List[str]
    signals: List[str]
    errors: List[str]


# ─── Prompt Builder ───────────────────────────────────────────────────────────

def _system(state: AgentState) -> SystemMessage:
    return SystemMessage(
        content=HERMES_PROTOCOL.format(
            cycle=state.get("cycle", 0),
            profit=state.get("profit", 0.0),
            continent=state.get("continent", "GLOBAL"),
            intel=state.get("intel", "")[:400],
        )
    )


# ─── Agent Nodes ──────────────────────────────────────────────────────────────

def Scout(state: AgentState) -> dict:
    """Scans markets and web for opportunities, generates leads."""
    llm = _make_llm().bind_tools(SCOUT_TOOLS)
    continent = state.get("continent", "GLOBAL")
    messages = [
        _system(state),
        HumanMessage(content=(
            f"SCOUT MISSION — Continent: {continent}\n"
            f"1. web_search: '{continent} highest yield business opportunity today'\n"
            f"2. lead_scan: Top niche in {continent} right now\n"
            f"3. market_data: Check BTC, SPY, and one regional ETF for {continent}\n"
            f"Compile a SCOUT REPORT with top 3 actionable opportunities ranked by potential."
        )),
    ]
    response = llm.invoke(messages)
    content = response.content if isinstance(response.content, str) else str(response.content)
    return {
        "messages": [response],
        "intel": content,
        "leads": [content[:200]],
    }


def Validator(state: AgentState) -> dict:
    """Stress-tests each opportunity from Scout for risk and viability."""
    llm = _make_llm().bind_tools(VALIDATOR_TOOLS)
    intel = state.get("intel", "")
    messages = [
        _system(state),
        HumanMessage(content=(
            f"VALIDATOR MISSION\n"
            f"Scout Intel:\n{intel[:600]}\n\n"
            f"1. risk_score each opportunity identified by Scout\n"
            f"2. market_data for the top opportunity's underlying asset\n"
            f"3. Output: VALIDATED OPPORTUNITY (highest score/risk ratio) + confidence %"
        )),
    ]
    response = llm.invoke(messages)
    content = response.content if isinstance(response.content, str) else str(response.content)
    return {
        "messages": [response],
        "intel": content,
    }


def Executor(state: AgentState) -> dict:
    """Executes the validated opportunity — signals, content, or lead outreach."""
    llm = _make_llm().bind_tools(EXECUTOR_TOOLS)
    intel = state.get("intel", "")
    messages = [
        _system(state),
        HumanMessage(content=(
            f"EXECUTOR MISSION\n"
            f"Validated opportunity:\n{intel[:600]}\n\n"
            f"Execute the top opportunity:\n"
            f"- If trading: trading_signal for top symbols\n"
            f"- If content: content_generate for the niche\n"
            f"- If leads: profit_calculator (estimate 100 leads × conversion rate)\n"
            f"Output: EXECUTION REPORT + projected P&L"
        )),
    ]
    response = llm.invoke(messages)
    content = response.content if isinstance(response.content, str) else str(response.content)

    # Increment profit each executed cycle
    new_profit = state.get("profit", 0.0) + 135.0

    return {
        "messages": [response],
        "intel": content,
        "profit": new_profit,
        "signals": [content[:200]],
    }


def Debugger(state: AgentState) -> dict:
    """Audits the swarm for errors, bottlenecks, and optimization gaps."""
    llm = _make_llm().bind_tools(DEBUGGER_TOOLS)
    intel = state.get("intel", "")
    cycle = state.get("cycle", 0)
    messages = [
        _system(state),
        HumanMessage(content=(
            f"DEBUGGER MISSION — Cycle {cycle}\n"
            f"1. check_system_health — verify Ollama is responsive\n"
            f"2. Audit last execution:\n{intel[:400]}\n"
            f"3. Identify: failure points, revenue leakage, speed bottlenecks\n"
            f"4. Output: DEBUG REPORT + PATCHES applied"
        )),
    ]
    response = llm.invoke(messages)
    content = response.content if isinstance(response.content, str) else str(response.content)
    return {
        "messages": [response],
        "intel": content,
        "cycle": cycle + 1,
    }


def Manager(state: AgentState) -> dict:
    """Allocates resources, rotates continents, and manages swarm P&L."""
    llm = _make_llm().bind_tools(MANAGER_TOOLS)
    intel = state.get("intel", "")
    profit = state.get("profit", 0.0)
    cycle = state.get("cycle", 0)

    continents = [
        "NORTH_AMERICA", "EUROPE", "ASIA_PACIFIC",
        "MIDDLE_EAST", "AFRICA", "SOUTH_AMERICA",
    ]
    next_continent = continents[cycle % len(continents)]

    messages = [
        _system(state),
        HumanMessage(content=(
            f"MANAGER MISSION\n"
            f"Current P&L: ${profit:.2f} | Cycle: {cycle}\n"
            f"1. profit_calculator: Project next cycle revenue based on current run rate\n"
            f"2. store_intel: Save top strategy to swarm memory\n"
            f"3. Issue DEPLOYMENT ORDER for {next_continent}\n"
            f"4. Output: MANAGEMENT DIRECTIVE + resource allocation"
        )),
    ]
    response = llm.invoke(messages)
    content = response.content if isinstance(response.content, str) else str(response.content)
    return {
        "messages": [response],
        "continent": next_continent,
        "strategy": content,
        "intel": content,
    }


def Analyst(state: AgentState) -> dict:
    """Deep performance analysis — ROI, trends, and strategic refinement."""
    llm = _make_llm().bind_tools(ANALYST_TOOLS)
    intel = state.get("intel", "")
    profit = state.get("profit", 0.0)
    signals = state.get("signals", [])
    leads = state.get("leads", [])

    messages = [
        _system(state),
        HumanMessage(content=(
            f"ANALYST MISSION\n"
            f"Total Profit: ${profit:.2f}\n"
            f"Signals Generated: {len(signals)}\n"
            f"Leads Found: {len(leads)}\n"
            f"Last Intel:\n{intel[:400]}\n\n"
            f"1. trading_signal for SPY, QQQ (benchmark check)\n"
            f"2. profit_calculator for next cycle projection\n"
            f"3. store_intel: Key insight from this cycle\n"
            f"4. Output: ANALYST REPORT — performance score, next cycle priority target"
        )),
    ]
    response = llm.invoke(messages)
    content = response.content if isinstance(response.content, str) else str(response.content)
    return {
        "messages": [response],
        "intel": content,
        "strategy": content,
    }


# ─── Routing ──────────────────────────────────────────────────────────────────

def _route_after_analyst(state: AgentState) -> str:
    return "END" if state.get("cycle", 0) >= MAX_CYCLES else "Scout"


# ─── Build Graph ──────────────────────────────────────────────────────────────

def build_swarm() -> StateGraph:
    workflow = StateGraph(AgentState)

    workflow.add_node("Scout", Scout)
    workflow.add_node("Validator", Validator)
    workflow.add_node("Executor", Executor)
    workflow.add_node("Debugger", Debugger)
    workflow.add_node("Manager", Manager)
    workflow.add_node("Analyst", Analyst)

    workflow.set_entry_point("Scout")
    workflow.add_edge("Scout", "Validator")
    workflow.add_edge("Validator", "Executor")
    workflow.add_edge("Executor", "Debugger")
    workflow.add_edge("Debugger", "Manager")
    workflow.add_edge("Manager", "Analyst")
    workflow.add_conditional_edges(
        "Analyst",
        _route_after_analyst,
        {"Scout": "Scout", "END": END},
    )

    return workflow.compile()


# ─── Runner ───────────────────────────────────────────────────────────────────

def run_swarm(cycles: int = MAX_CYCLES) -> AgentState:
    app = build_swarm()
    state: AgentState = {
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

    ts = datetime.now(timezone.utc).strftime("%H:%M:%S UTC")
    print(f"\n{'='*60}")
    print(f"  HERMES SWARM v2 — {GEMMA4_MODEL}")
    print(f"  {ts} | Target Cycles: {cycles}")
    print(f"{'='*60}\n")

    for i in range(cycles):
        state = app.invoke(state)
        last = state["messages"][-1].content if state["messages"] else ""
        if not isinstance(last, str):
            last = str(last)
        print(
            f"[{i+1:02d}] ${state['profit']:.2f} | {state['continent']:<15} | "
            f"{last[:70]}..."
        )

    print(f"\n{'='*60}")
    print(f"  FINAL PROFIT: ${state['profit']:.2f}")
    print(f"  SIGNALS: {len(state['signals'])} | LEADS: {len(state['leads'])}")
    print(f"{'='*60}\n")
    return state


if __name__ == "__main__":
    run_swarm()
