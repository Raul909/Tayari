import logging
from datetime import datetime
from fastapi import Request, APIRouter, BackgroundTasks, HTTPException
from typing import Literal, Optional

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)
router = APIRouter()

FEEDBACK_EMAIL = "contact@launchpixel.in"

# FormSubmit's alias for FEEDBACK_EMAIL, issued when the form was activated for
# tayari.pages.dev. Posting to the alias instead of the address keeps the inbox
# out of every client bundle and APK, where scrapers would otherwise find it.
# The web app, the lite pages and the phone app all use the same alias.
FORMSUBMIT_ENDPOINT = "https://formsubmit.co/ajax/bc7b96d4113e366589fd2e528232a340"

# FormSubmit.co refuses requests that arrive without a browser-style referring
# origin ("FormSubmit will not work in pages browsed as HTML files"). A browser
# sends this automatically; a server-side httpx call must set it explicitly, or
# the POST is rejected with HTTP 200 + {"success": "false"}. Use the Tayari web
# origin (the same domain the activated form is registered against).
_FORMSUBMIT_ORIGIN = "https://tayari.pages.dev"


class FeedbackCreate(BaseModel):
    # "feedback" (a rating, maybe a comment) or "bug" (a problem report, where a
    # description is required and a rating is not). Older app versions send
    # neither field and are treated as "feedback".
    kind: Literal["feedback", "bug"] = "feedback"
    rating: Optional[int] = None
    subject: Optional[str] = Field(default=None, max_length=64)
    comment: Optional[str] = Field(default=None, max_length=4000)
    # Where to reply, for people who are not signed in. Optional.
    contact: Optional[str] = Field(default=None, max_length=254)
    # What the client was showing when the report was made: page, app and
    # version, browser, screen, connection. Lets a bug be reproduced without a
    # back-and-forth. Small and flat by construction (see _context_text).
    context: Optional[dict] = None
    # True when the client already delivered the email itself. Browsers and the
    # phone app post to FormSubmit directly (FormSubmit refuses datacenter
    # addresses), then call this endpoint only to record the feedback. Without
    # the flag, this endpoint sends the email as well — which is what app
    # versions released before the flag existed still rely on.
    email_sent: bool = False


RATING_MAP = {
    1: "1/5 – Very poor",
    2: "2/5 – Poor",
    3: "3/5 – Okay",
    4: "4/5 – Good",
    5: "5/5 – Very good",
}


def _context_text(context: Optional[dict]) -> str:
    """The client's context as short "key: value" lines (never nested, capped)."""
    if not context:
        return ""
    lines = []
    for key, value in list(context.items())[:15]:
        if isinstance(value, (dict, list)):
            continue
        lines.append(f"{str(key)[:40]}: {str(value)[:200]}")
    return "\n".join(lines)


async def _send_feedback_email(
    rating: Optional[int], subject: Optional[str], comment: Optional[str],
    kind: str = "feedback", reply_to: Optional[str] = None, context: Optional[dict] = None,
) -> bool:
    """Send feedback to contact@launchpixel.in via FormSubmit.co.

    Returns True on success, False on failure.  Never raises — the caller
    decides what to do with the result.
    """
    import httpx

    rating_text = RATING_MAP.get(rating, "Not rated") if rating else "Not rated"
    subject_text = "Problem report" if kind == "bug" else (subject or "General")

    body = (
        f"{'Problem report' if kind == 'bug' else 'Feedback'} from Tayari\n\n"
        f"Rating: {rating_text}\n"
        f"Subject: {subject_text}\n"
        f"Reply to: {reply_to or 'not given'}\n\n"
        f"{comment or 'No comment provided.'}\n"
    )
    details = _context_text(context)
    if details:
        body += f"\nDetails\n{details}\n"

    payload = {
        "rating": rating_text,
        "subject": subject_text,
        "message": body,
        "_subject": f"Tayari {subject_text} ({rating_text})",
    }
    if reply_to:
        payload["_replyto"] = reply_to

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            res = await client.post(
                FORMSUBMIT_ENDPOINT,
                json=payload,
                # Required — without a referring origin FormSubmit rejects the
                # POST (still HTTP 200, but body {"success": "false"}).
                headers={
                    "Origin": _FORMSUBMIT_ORIGIN,
                    "Referer": f"{_FORMSUBMIT_ORIGIN}/",
                },
            )
            res.raise_for_status()
            # FormSubmit signals real failures in the JSON body, not the HTTP
            # status: an unactivated form or a missing origin returns 200 with
            # {"success": "false"}. Treat that as a delivery failure so the
            # caller doesn't report success for an email that never went out.
            data = res.json()
        if str(data.get("success", "")).lower() != "true":
            logger.error(
                "FormSubmit.co did not deliver: %s", data.get("message", data)
            )
            return False
        logger.info("Feedback email sent to %s via FormSubmit.co.", FEEDBACK_EMAIL)
        return True
    except Exception as e:
        logger.error("FormSubmit.co delivery failed: %s", e)
        return False


async def _save_to_db(
    rating: Optional[int], subject: Optional[str], comment: Optional[str],
    user_id: Optional[str] = None, kind: str = "feedback",
    contact: Optional[str] = None, context: Optional[dict] = None,
) -> bool:
    """Best-effort persist to the database. Returns True on success."""
    try:
        import json

        from app.db import SessionLocal
        from app.models.db_models import FeedbackORM

        async with SessionLocal() as session:
            session.add(FeedbackORM(
                rating=rating, subject=subject, comment=comment, user_id=user_id,
                kind=kind, contact=contact,
                context=json.dumps(context)[:4000] if context else None,
            ))
            await session.commit()
        logger.info("Feedback saved to database.")
        return True
    except Exception as e:
        logger.warning("Could not save feedback to DB (non-fatal): %s", e)
        return False


async def _feedback_user(request: Request) -> tuple[Optional[str], Optional[str]]:
    """(user id, account email) when signed in. Feedback never fails over a session problem."""
    from app.db import SessionLocal
    from app.models.db_models import UserCredentialORM
    from app.services.auth import _resolve, get_token_from_request

    if get_token_from_request(request) is None:
        return None, None
    try:
        async with SessionLocal() as session:
            user = await _resolve(request, session)
            if user is None:
                return None, None
            cred = await session.get(UserCredentialORM, user.id)
            return user.id, (cred.email if cred else None)
    except Exception:  # noqa: BLE001
        return None, None


@router.post("/feedback")
async def submit_feedback(feedback: FeedbackCreate, request: Request):
    """Submit user feedback — always sends the email, tries DB save.

    The email to contact@launchpixel.in is the primary delivery channel.
    The DB save is secondary (nice-to-have for analytics).  Neither
    failing should block the other, and the endpoint returns 200 as long
    as the email goes out.
    """
    if feedback.kind == "feedback" and not (feedback.rating and 1 <= feedback.rating <= 5):
        raise HTTPException(status_code=400, detail="Choose a rating from 1 to 5.")
    if feedback.rating is not None and not (1 <= feedback.rating <= 5):
        raise HTTPException(status_code=400, detail="Rating must be between 1 and 5.")
    if feedback.kind == "bug" and len((feedback.comment or "").strip()) < 5:
        raise HTTPException(status_code=400, detail="Say what went wrong in a few words.")

    user_id, account_email = await _feedback_user(request)
    reply_to = account_email or (feedback.contact or "").strip() or None

    # 1. Send the email (primary — must succeed for a 200 response), unless
    #    the client already has.
    email_ok = feedback.email_sent or await _send_feedback_email(
        feedback.rating, feedback.subject, feedback.comment,
        kind=feedback.kind, reply_to=reply_to, context=feedback.context,
    )

    # 2. Try to save to database (secondary — failure is logged, not fatal).
    db_ok = await _save_to_db(
        feedback.rating, feedback.subject, feedback.comment, user_id,
        kind=feedback.kind, contact=reply_to, context=feedback.context,
    )

    if not email_ok:
        raise HTTPException(
            status_code=502,
            detail="Could not deliver feedback email. Please try again.",
        )

    return {
        "success": True,
        "message": "Feedback submitted successfully",
        "saved_to_db": db_ok,
    }
