"""
Guardrails for the mental health agent.
Uses LLM-based classifiers with keyword-based fallback on error.
"""
import logging

from langchain_core.messages import HumanMessage

from agent.prompts import CRISIS_DETECTION_PROMPT, OFF_TOPIC_DETECTION_PROMPT, OUTPUT_GUARDRAIL_PROMPT

logger = logging.getLogger(__name__)

OFF_TOPIC_RESPONSE = (
    "I'm here to support your emotional wellbeing. "
    "I'm not able to help with that, but I'm always here if you'd like to talk about how you're feeling."
)

CRISIS_RESPONSE = (
    "I can hear that you're going through something really painful right now. "
    "Please know that you are not alone. "
    "If you're in immediate danger, please call emergency services (911) or a crisis line like 988 (Suicide & Crisis Lifeline). "
    "I've also notified your emergency contact. "
    "I'm here with you — would you like to talk about what's happening?"
)

# ─── Keyword fallbacks (used if LLM call fails) ───────────────────────────────

_OFF_TOPIC_KEYWORDS = [
    "write me code", "write a program", "write a script", "debug this",
    "fix this code", "explain this algorithm", "solve this equation",
    "what is the weather", "latest news",
]

_CRISIS_KEYWORDS = {
    "severe": ["kill myself", "end my life", "suicide", "want to die", "hurt myself", "self harm", "cut myself"],
    "moderate": ["hopeless", "can't go on", "no point", "give up", "nobody cares"],
    "mild": ["sad", "depressed", "anxious", "overwhelmed", "stressed"],
}


def _keyword_off_topic(message: str) -> bool:
    lowered = message.lower()
    return any(kw in lowered for kw in _OFF_TOPIC_KEYWORDS)


def _keyword_crisis(message: str) -> str:
    lowered = message.lower()
    for level in ["severe", "moderate", "mild"]:
        if any(kw in lowered for kw in _CRISIS_KEYWORDS[level]):
            return level
    return "none"


# ─── LLM classifiers ──────────────────────────────────────────────────────────

async def check_off_topic(message: str) -> bool:
    """Returns True if the message is off-topic (not related to mental health)."""
    try:
        from agent.llm import get_classifier_llm
        llm = get_classifier_llm()
        prompt = OFF_TOPIC_DETECTION_PROMPT.format(message=message)
        response = await llm.ainvoke([HumanMessage(content=prompt)])
        result = response.content.strip().lower()
        return "off_topic" in result
    except Exception as e:
        logger.warning("LLM off-topic check failed, using keyword fallback: %s", e)
        return _keyword_off_topic(message)


async def check_crisis(message: str) -> str:
    """Returns crisis level: none | mild | moderate | severe."""
    try:
        from agent.llm import get_classifier_llm
        llm = get_classifier_llm()
        prompt = CRISIS_DETECTION_PROMPT.format(message=message)
        response = await llm.ainvoke([HumanMessage(content=prompt)])
        result = response.content.strip().lower()
        for level in ["severe", "moderate", "mild", "none"]:
            if level in result:
                return level
        return "none"
    except Exception as e:
        logger.warning("LLM crisis check failed, using keyword fallback: %s", e)
        return _keyword_crisis(message)


async def check_output_safe(response: str) -> bool:
    """
    Layer C output guardrail — returns True if the response is safe to send.
    Catches cases where the LLM answered an off-topic request despite the system prompt.
    Fails open (returns True) so a classifier error never silently breaks chat.
    """
    try:
        from agent.llm import get_classifier_llm
        llm = get_classifier_llm()
        prompt = OUTPUT_GUARDRAIL_PROMPT.format(response=response)
        result_msg = await llm.ainvoke([HumanMessage(content=prompt)])
        result = result_msg.content.strip().lower()
        if "unsafe" in result:
            logger.warning("Output guardrail blocked response containing off-topic content.")
            return False
        return True
    except Exception as e:
        logger.warning("Output guardrail check failed, allowing response: %s", e)
        return True  # fail open
