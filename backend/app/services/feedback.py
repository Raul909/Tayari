"""
Gets feedback to the team: by email, which is what counts, and into the database.

The email goes through FormSubmit, a form service, so that no mail password is needed.
"""

import json
import logging
from typing import Optional

import httpx

from app.db import SessionLocal
from app.models.db_models import FeedbackORM

logger = logging.getLogger(__name__)

# FormSubmit's name for our address, given out when the form was activated. The apps use it as
# well, so the address itself is nowhere for scrapers to find.
_FORM = "https://formsubmit.co/ajax/bc7b96d4113e366589fd2e528232a340"

# FormSubmit refuses a request that does not say which page it comes from. A browser says so by
# itself. This has to be the site that the form was activated for.
_ORIGIN = "https://tayari.pages.dev"

_RATINGS = {
    1: "1/5 – Very poor",
    2: "2/5 – Poor",
    3: "3/5 – Okay",
    4: "4/5 – Good",
    5: "5/5 – Very good",
}

_MAX_CONTEXT_LINES = 15


async def send_email(
    kind: str, rating: Optional[int], subject: Optional[str], comment: Optional[str],
    reply_to: Optional[str], context: Optional[dict],
) -> bool:
    """False when it was not delivered. The reason is in the log."""
    is_bug = kind == "bug"
    rating_text = _RATINGS.get(rating, "Not rated")
    subject_text = "Problem report" if is_bug else (subject or "General")
    message = (
        f"{'Problem report' if is_bug else 'Feedback'} from Tayari\n\n"
        f"Rating: {rating_text}\n"
        f"Subject: {subject_text}\n"
        f"Reply to: {reply_to or 'not given'}\n\n"
        f"{comment or 'No comment provided.'}\n"
    )
    details = _context_text(context or {})
    if details:
        message += f"\nDetails\n{details}\n"

    form = {
        "rating": rating_text,
        "subject": subject_text,
        "message": message,
        "_subject": f"Tayari {subject_text} ({rating_text})",
    }
    if reply_to:
        form["_replyto"] = reply_to

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(
                _FORM, json=form, headers={"Origin": _ORIGIN, "Referer": f"{_ORIGIN}/"}
            )
        response.raise_for_status()
        answer = response.json()
    except Exception as e:  # noqa: BLE001
        logger.error("FormSubmit.co delivery failed: %s", e)
        return False
    # It answers 200 even when it sends nothing. Only the body tells.
    if str(answer.get("success", "")).lower() != "true":
        logger.error("FormSubmit.co did not deliver: %s", answer.get("message", answer))
        return False
    return True


def _context_text(context: dict) -> str:
    """What the app said about itself, one short line each. Nothing nested."""
    return "\n".join(
        f"{str(key)[:40]}: {str(value)[:200]}"
        for key, value in list(context.items())[:_MAX_CONTEXT_LINES]
        if not isinstance(value, (dict, list))
    )


async def save(
    kind: str, rating: Optional[int], subject: Optional[str], comment: Optional[str],
    contact: Optional[str], context: Optional[dict], user_id: Optional[str],
) -> bool:
    """False when it was not saved."""
    try:
        async with SessionLocal() as session:
            session.add(FeedbackORM(
                kind=kind, rating=rating, subject=subject, comment=comment, contact=contact,
                context=json.dumps(context)[:4000] if context else None,
                user_id=user_id,
            ))
            await session.commit()
        return True
    except Exception as e:  # noqa: BLE001
        logger.warning("Could not save feedback to DB (non-fatal): %s", e)
        return False
