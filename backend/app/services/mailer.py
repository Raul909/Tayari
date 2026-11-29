"""
Outgoing email over plain SMTP — used for password reset links only.

Any provider works (Hostinger mail, Gmail with an app password, Resend's SMTP
relay, …): set SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD and SMTP_FROM.
Without them `send_email` refuses, and the reset endpoint says reset by email
is not available rather than pretending a message went out.
"""

import asyncio
import logging
import smtplib
import ssl
from email.message import EmailMessage

from app.config import settings

logger = logging.getLogger(__name__)


def _send_sync(to: str, subject: str, text: str) -> None:
    msg = EmailMessage()
    msg["From"] = settings.smtp_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)

    context = ssl.create_default_context()
    if settings.smtp_ssl:
        with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, context=context, timeout=20) as smtp:
            smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(msg)
    else:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
            smtp.starttls(context=context)
            smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(msg)


async def send_email(to: str, subject: str, text: str) -> bool:
    """Send a plain-text email. Returns False (and logs) on any failure."""
    if not settings.smtp_configured:
        return False
    try:
        await asyncio.to_thread(_send_sync, to, subject, text)
        return True
    except Exception as e:  # noqa: BLE001
        logger.error(f"SMTP send to {to.split('@')[-1]} failed: {type(e).__name__}: {e}")
        return False
