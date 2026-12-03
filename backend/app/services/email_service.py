"""
Service: Email (Resend)
Location: backend/app/services/email_service.py

Sends the contact-form emails through the Resend API.

Env vars:
  RESEND_API_KEY                 required (starts with re_)
  EMAIL_FROM                     e.g. "Portfolio <onboarding@resend.dev>"
                                 (RESEND_FROM_EMAIL is also accepted)
  NOTIFY_EMAIL                   where owner notifications go
                                 (CONTACT_NOTIFICATION_EMAIL is also accepted)
  AUTO_REPLY                     "true" / "false" - thank-you email to the visitor
  OWNER_NAME                     optional, used in the auto-reply sign-off

Every function returns True/False and never raises, so an email problem can
never break the contact form.
"""

import json
import logging
import os
import urllib.error
import urllib.request
from html import escape

logger = logging.getLogger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"
TIMEOUT_SECONDS = 8


def _send_email(to, subject, html, reply_to=None):
    """
    Send an email using the Resend API.
    Returns True on success and False on failure.
    """

    api_key = os.getenv("RESEND_API_KEY")
    from_email = (
        os.getenv("EMAIL_FROM")
        or os.getenv("RESEND_FROM_EMAIL")
        or "Portfolio <onboarding@resend.dev>"
    )

    if not api_key:
        logger.warning("RESEND_API_KEY is not set; skipping email.")
        return False

    payload = {
        "from": from_email,
        "to": [to],
        "subject": subject,
        "html": html,
    }
    if reply_to:
        payload["reply_to"] = reply_to

    request = urllib.request.Request(
        RESEND_API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            # Resend sits behind Cloudflare, which blocks the default
            # "Python-urllib" User-Agent with error code 1010.
            "User-Agent": "victor-portfolio-backend/1.0",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return 200 <= response.status < 300

    except urllib.error.HTTPError as error:
        logger.error(
            "Resend API error: %s - %s",
            error.code,
            error.read().decode("utf-8", errors="replace"),
        )
        return False

    except Exception:
        logger.exception("Unable to send email.")
        return False


def send_contact_notification(message):
    """Notify the portfolio owner about a new contact submission."""

    recipient = os.getenv("NOTIFY_EMAIL") or os.getenv("CONTACT_NOTIFICATION_EMAIL")

    if not recipient:
        logger.warning("NOTIFY_EMAIL is not configured.")
        return False

    name = escape(str(message.get("name", "")))
    email = escape(str(message.get("email", "")))
    subject = escape(str(message.get("subject", "New contact message")))
    content = escape(str(message.get("message", ""))).replace("\n", "<br>")

    html = f"""
    <h2>New Portfolio Contact Message</h2>
    <p><strong>Name:</strong> {name}</p>
    <p><strong>Email:</strong> {email}</p>
    <p><strong>Subject:</strong> {subject}</p>
    <hr>
    <p>{content}</p>
    """

    # Keep the subject on one line (a newline in a subject is rejected).
    clean_subject = " ".join(str(message.get("subject", "New contact message")).split())

    return _send_email(
        recipient,
        f"Portfolio Contact: {clean_subject}",
        html,
        reply_to=message.get("email"),
    )


def send_auto_reply(message):
    """Send an acknowledgement to the person who submitted the form."""

    auto_reply = os.getenv("AUTO_REPLY", "true").strip().lower()
    if auto_reply not in {"1", "true", "yes", "on"}:
        logger.info("Auto-reply is disabled.")
        return False

    recipient = message.get("email")

    if not recipient:
        return False

    name = escape(str(message.get("name", "there")))
    owner = escape(os.getenv("OWNER_NAME", "Victor Lewis Machariah"))

    html = f"""
    <h2>Thank you for reaching out!</h2>
    <p>Hello {name},</p>
    <p>Thank you for contacting me through my portfolio.</p>
    <p>Your message has been received successfully. I will
    review it and get back to you as soon as possible.</p>
    <p>Best regards,<br>{owner}</p>
    """

    return _send_email(
        recipient,
        "Thank you for contacting me",
        html,
        reply_to=os.getenv("NOTIFY_EMAIL") or os.getenv("CONTACT_NOTIFICATION_EMAIL"),
    )