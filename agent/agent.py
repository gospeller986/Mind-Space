"""
LangGraph mental health agent — Phase 4.
Graph: classify → (off_topic | respond)
Streaming: stream_agent() yields token/done events for SSE endpoints.
"""
import logging
from typing import AsyncGenerator, Dict, List, TypedDict

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.graph import END, StateGraph

from agent.guardrails import (
    CRISIS_RESPONSE,
    OFF_TOPIC_RESPONSE,
    check_crisis,
    check_off_topic,
    check_output_safe,
)
from agent.llm import get_llm
from agent.prompts import MENTAL_HEALTH_SYSTEM_PROMPT

logger = logging.getLogger(__name__)


# ─── Graph state ──────────────────────────────────────────────────────────────

class AgentState(TypedDict):
    message: str
    history: List[Dict[str, str]]
    off_topic: bool
    crisis_level: str
    reply: str


# ─── Nodes ────────────────────────────────────────────────────────────────────

async def classify_node(state: AgentState) -> AgentState:
    """Run guardrails in parallel: off-topic check + crisis check."""
    import asyncio
    off_topic, crisis_level = await asyncio.gather(
        check_off_topic(state["message"]),
        check_crisis(state["message"]),
    )
    return {**state, "off_topic": off_topic, "crisis_level": crisis_level}


async def respond_node(state: AgentState) -> AgentState:
    """Call the LLM with full conversation history and system prompt."""
    llm = get_llm()

    messages = [SystemMessage(content=MENTAL_HEALTH_SYSTEM_PROMPT)]

    # Inject conversation history (last 20 messages already trimmed by caller)
    for turn in state["history"]:
        if turn["role"] == "user":
            messages.append(HumanMessage(content=turn["content"]))
        else:
            messages.append(AIMessage(content=turn["content"]))

    # Append current user message (history may already include it; if not, add)
    last_history_content = state["history"][-1]["content"] if state["history"] else None
    if last_history_content != state["message"]:
        messages.append(HumanMessage(content=state["message"]))

    try:
        response = await llm.ainvoke(messages)
        reply = response.content.strip()
    except Exception as e:
        logger.error("LLM call failed: %s", e)
        reply = (
            "I'm sorry, I'm having a little trouble right now. "
            "Please know I'm here for you — could you share a bit more about how you're feeling?"
        )

    # Layer C: output guardrail
    if not await check_output_safe(reply):
        reply = OFF_TOPIC_RESPONSE

    if state["crisis_level"] == "severe":
        reply = CRISIS_RESPONSE + "\n\n" + reply

    return {**state, "reply": reply}


async def off_topic_node(state: AgentState) -> AgentState:
    return {**state, "reply": OFF_TOPIC_RESPONSE}


# ─── Routing ──────────────────────────────────────────────────────────────────

def route_after_classify(state: AgentState) -> str:
    return "off_topic" if state["off_topic"] else "respond"


# ─── Build graph ──────────────────────────────────────────────────────────────

def _build_graph() -> StateGraph:
    graph = StateGraph(AgentState)

    graph.add_node("classify", classify_node)
    graph.add_node("respond", respond_node)
    graph.add_node("off_topic", off_topic_node)

    graph.set_entry_point("classify")
    graph.add_conditional_edges("classify", route_after_classify, {
        "respond": "respond",
        "off_topic": "off_topic",
    })
    graph.add_edge("respond", END)
    graph.add_edge("off_topic", END)

    return graph.compile()


_graph = _build_graph()


# ─── Public interface ─────────────────────────────────────────────────────────

async def run_agent(message: str, session_history: List[Dict[str, str]]) -> Dict:
    """
    Run the LangGraph agent.

    Returns:
        {"reply": str, "crisis_level": str, "off_topic": bool}
    """
    initial: AgentState = {
        "message": message,
        "history": session_history,
        "off_topic": False,
        "crisis_level": "none",
        "reply": "",
    }

    result = await _graph.ainvoke(initial)

    return {
        "reply": result["reply"],
        "crisis_level": result["crisis_level"],
        "off_topic": result["off_topic"],
    }


async def stream_agent(
    message: str,
    session_history: List[Dict[str, str]],
) -> AsyncGenerator[Dict, None]:
    """
    Async generator for streaming responses.
    Yields {"type": "token", "content": str}
    then   {"type": "done", "crisis_level": str, "off_topic": bool, "full_reply": str}
    """
    import asyncio

    off_topic, crisis_level = await asyncio.gather(
        check_off_topic(message),
        check_crisis(message),
    )

    if off_topic:
        yield {"type": "token", "content": OFF_TOPIC_RESPONSE}
        yield {"type": "done", "crisis_level": "none", "off_topic": True, "full_reply": OFF_TOPIC_RESPONSE}
        return

    llm = get_llm()
    lc_messages = [SystemMessage(content=MENTAL_HEALTH_SYSTEM_PROMPT)]
    for turn in session_history:
        if turn["role"] == "user":
            lc_messages.append(HumanMessage(content=turn["content"]))
        else:
            lc_messages.append(AIMessage(content=turn["content"]))

    last_content = session_history[-1]["content"] if session_history else None
    if last_content != message:
        lc_messages.append(HumanMessage(content=message))

    # Buffer full LLM response so Layer C output guardrail can inspect it
    llm_reply = ""
    try:
        async for chunk in llm.astream(lc_messages):
            token = chunk.content
            if token:
                llm_reply += token
    except Exception as e:
        logger.error("LLM streaming failed: %s", e)
        llm_reply = "I'm sorry, I'm having a little trouble right now. Please know I'm here for you."

    # Layer C: output guardrail — replace with redirect if unsafe
    if not await check_output_safe(llm_reply):
        llm_reply = OFF_TOPIC_RESPONSE

    full_reply = ""
    if crisis_level == "severe":
        prefix = CRISIS_RESPONSE + "\n\n"
        full_reply = prefix
        yield {"type": "token", "content": prefix}

    full_reply += llm_reply

    # Yield buffered reply in word-level chunks to preserve streaming appearance
    words = llm_reply.split(" ")
    for i, word in enumerate(words):
        chunk = word + (" " if i < len(words) - 1 else "")
        yield {"type": "token", "content": chunk}

    yield {"type": "done", "crisis_level": crisis_level, "off_topic": False, "full_reply": full_reply}
