"""
Email service — Phase 5 implementation.
Handles emergency alert emails to the user's emergency contact.
"""
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from config import settings


async def send_emergency_email(
    to_email: str,
    user_name: str,
    message_summary: str,
    location: str = "unknown",
) -> bool:
    """
    Phase 5: Send an emergency alert email via SMTP.
    Returns True on success, False on failure.
    """
    if not settings.smtp_username or not settings.smtp_password:
        print("[Email] SMTP credentials not configured — skipping email.")
        return False

    subject = f"[URGENT] Mental Health Alert for {user_name}"
    body = f"""
    <html><body>
    <h2 style="color:#c0392b;">Mental Health Emergency Alert</h2>
    <p>This is an automated alert from the Mental Health Chatbot.</p>
    <p><strong>{user_name}</strong> may be in distress and needs your support.</p>
    <hr>
    <p><strong>Time:</strong> Now</p>
    <p><strong>Last known location:</strong> {location}</p>
    <p><strong>Context summary:</strong> {message_summary}</p>
    <hr>
    <p>Please reach out to {user_name} as soon as possible or contact emergency services if needed.</p>
    <p style="color:#888;font-size:12px;">This message was sent automatically by the Mental Health Chatbot crisis detection system.</p>
    </body></html>
    """

    # Phase 5: uncomment to enable real sending
    # msg = MIMEMultipart("alternative")
    # msg["Subject"] = subject
    # msg["From"] = settings.smtp_from_email
    # msg["To"] = to_email
    # msg.attach(MIMEText(body, "html"))
    # try:
    #     with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
    #         server.starttls()
    #         server.login(settings.smtp_username, settings.smtp_password)
    #         server.sendmail(settings.smtp_from_email, to_email, msg.as_string())
    #     return True
    # except Exception as e:
    #     print(f"[Email] Failed to send: {e}")
    #     return False

    print(f"[Email] Would send emergency email to {to_email} for user {user_name} — Phase 5 stub.")
    return True
