"""
Sends SMS through Twilio.

Without the three TWILIO_ settings it only logs what it would have sent, so the whole flow can
be tried locally. A Twilio trial account reaches only the numbers verified in its console.
"""

import asyncio
import logging

import aiohttp

from app.config import settings
from app.models.schemas import AlertResponse

logger = logging.getLogger(__name__)

TWILIO_API_ROOT = "https://api.twilio.com/2010-04-01"

# Three SMS parts.
MAX_SMS_LEN = 480


def twilio_configured() -> bool:
    return bool(
        settings.twilio_account_sid
        and settings.twilio_auth_token
        and settings.twilio_from_number
    )


async def _send_one(
    session: aiohttp.ClientSession, to_number: str, message: str,
) -> tuple[str, bool, str | None]:
    """Returns the number, whether Twilio took it, and its message id or the reason."""
    url = f"{TWILIO_API_ROOT}/Accounts/{settings.twilio_account_sid}/Messages.json"
    data = {"To": to_number, "From": settings.twilio_from_number, "Body": message}
    auth = aiohttp.BasicAuth(settings.twilio_account_sid, settings.twilio_auth_token)
    try:
        async with session.post(
            url, data=data, auth=auth, timeout=aiohttp.ClientTimeout(total=15)
        ) as resp:
            body = await resp.json(content_type=None)
            if resp.status in (200, 201):
                sid = body.get("sid") if isinstance(body, dict) else None
                logger.info(f"Twilio SMS queued to {to_number} (sid={sid})")
                return to_number, True, sid
            detail = body.get("message") if isinstance(body, dict) else str(body)
            logger.error(f"Twilio SMS to {to_number} failed ({resp.status}): {detail}")
            return to_number, False, detail
    except Exception as e:  # noqa: BLE001
        logger.error(f"Twilio SMS to {to_number} errored: {e}")
        return to_number, False, str(e)


async def _send_via_twilio(message: str, phone_numbers: list[str]) -> AlertResponse:
    async with aiohttp.ClientSession() as session:
        results = await asyncio.gather(
            *(_send_one(session, n, message) for n in phone_numbers)
        )

    sent = [n for n, ok, _ in results if ok]
    failed = [(n, d) for n, ok, d in results if not ok]

    if sent:
        msg = f"Sent to {len(sent)}/{len(phone_numbers)} recipient(s) via Twilio"
        if failed:
            msg += f" ({len(failed)} failed)"
        return AlertResponse(
            success=True, message=msg, sms_count=len(sent), advisory_preview=message[:100]
        )

    first_error = failed[0][1] if failed else "unknown error"
    return AlertResponse(
        success=False,
        message=f"All {len(phone_numbers)} Twilio send(s) failed: {first_error}",
        sms_count=0,
        advisory_preview=message[:100],
    )


async def send_sms_alert(message: str, phone_numbers: list[str]) -> AlertResponse:
    """Sends the message to every number. Never raises; the answer says what happened."""
    if not phone_numbers:
        return AlertResponse(
            success=False,
            message="No phone numbers provided",
            sms_count=0,
            advisory_preview=message[:100],
        )

    if len(message) > MAX_SMS_LEN:
        message = message[: MAX_SMS_LEN - 3] + "..."

    if twilio_configured():
        return await _send_via_twilio(message, phone_numbers)

    logger.warning(
        f"[SIMULATED SMS] Twilio not configured — would send to "
        f"{len(phone_numbers)} recipient(s): {message[:120]}"
    )
    return AlertResponse(
        success=True,
        message=(
            f"Simulated delivery to {len(phone_numbers)} recipient(s) — "
            "no SMS provider configured (set TWILIO_* env vars to send real SMS)"
        ),
        sms_count=len(phone_numbers),
        advisory_preview=message[:100],
    )
