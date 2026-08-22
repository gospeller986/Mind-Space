"""
Twilio service — Phase 5 implementation.
Handles emergency voice calls to the user's emergency contact.
"""
from config import settings


async def make_emergency_call(to_phone: str, user_name: str) -> bool:
    """
    Phase 5: Place a Twilio voice call to the emergency contact.
    Returns True on success, False on failure.
    """
    if not settings.twilio_account_sid or not settings.twilio_auth_token:
        print("[Twilio] Credentials not configured — skipping call.")
        return False

    # Phase 5: uncomment and install twilio package
    # from twilio.rest import Client
    # client = Client(settings.twilio_account_sid, settings.twilio_auth_token)
    # twiml = (
    #     f"<Response><Say>This is an automated mental health alert. "
    #     f"{user_name} may need immediate support. Please check on them.</Say></Response>"
    # )
    # call = client.calls.create(
    #     twiml=twiml,
    #     to=to_phone,
    #     from_=settings.twilio_phone_number,
    # )
    # return call.sid is not None

    print(f"[Twilio] Would call {to_phone} for user {user_name} — Phase 5 stub.")
    return True
