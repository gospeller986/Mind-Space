"""
Agent tools — stubs for Phase 5 implementation.
Each tool will be registered with the LangGraph agent in Phase 4/5.
"""


async def find_mental_health_experts(location: str, specialty: str = "") -> list[dict]:
    """
    Phase 5: Search for real mental health experts near the user using Tavily API.
    """
    return [{"message": "Expert search tool — coming in Phase 5", "location": location}]


async def trigger_emergency_call(user_name: str, emergency_phone: str) -> dict:
    """
    Phase 5: Place an emergency call via Twilio to the user's emergency contact.
    """
    return {"message": "Emergency call tool — coming in Phase 5", "phone": emergency_phone}


async def trigger_emergency_email(
    user_name: str,
    emergency_email: str,
    message_summary: str,
    location: str,
) -> dict:
    """
    Phase 5: Send an emergency alert email to the user's emergency contact.
    """
    return {"message": "Emergency email tool — coming in Phase 5", "email": emergency_email}
