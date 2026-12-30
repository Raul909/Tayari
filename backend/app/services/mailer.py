"""
Sends the password reset email, through any SMTP server (the SMTP_ settings).

Without those settings the reset endpoint says that reset by email is not available, rather
than pretend that a message went out.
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
        server = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, context=context, timeout=20)
    else:
        server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20)
    with server as smtp:
        if not settings.smtp_ssl:
            smtp.starttls(context=context)
        smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(msg)


async def send_email(to: str, subject: str, text: str) -> bool:
    """False when it could not be sent. The reason is in the log."""
    if not settings.smtp_configured:
        return False
    try:
        await asyncio.to_thread(_send_sync, to, subject, text)
        return True
    except Exception as e:  # noqa: BLE001
        logger.error(f"SMTP send to {to.split('@')[-1]} failed: {type(e).__name__}: {e}")
        return False
