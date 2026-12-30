"""Feedback and problem reports from people who use Tayari."""

from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.db import SessionLocal
from app.services import feedback as inbox
from app.services.auth import email_of, signed_in_user

router = APIRouter()


class FeedbackCreate(BaseModel):
    # Old versions of the app send no kind.
    kind: Literal["feedback", "bug"] = "feedback"
    rating: Optional[int] = None
    subject: Optional[str] = Field(default=None, max_length=64)
    comment: Optional[str] = Field(default=None, max_length=4000)
    # Where to reply, for someone who is not signed in.
    contact: Optional[str] = Field(default=None, max_length=254)
    # What the app showed at the time: page, version, screen, connection.
    context: Optional[dict] = None
    # The apps send the email themselves, because FormSubmit refuses the addresses of servers,
    # and call this only to record it. Old versions of the app do not, and rely on this route.
    email_sent: bool = False


async def _sender(request: Request) -> tuple[Optional[str], Optional[str]]:
    """The id and email of the account, if signed in. A problem with the session never stops feedback."""
    try:
        async with SessionLocal() as session:
            user = await signed_in_user(request, session)
            return (user.id, await email_of(session, user.id)) if user else (None, None)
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

    user_id, account_email = await _sender(request)
    reply_to = account_email or (feedback.contact or "").strip() or None
    emailed = feedback.email_sent or await inbox.send_email(
        feedback.kind, feedback.rating, feedback.subject, feedback.comment, reply_to, feedback.context
    )
    saved = await inbox.save(
        feedback.kind, feedback.rating, feedback.subject, feedback.comment, reply_to,
        feedback.context, user_id,
    )
    if not emailed:
        raise HTTPException(
            status_code=502, detail="Could not deliver feedback email. Please try again."
        )
    return {
        "success": True,
        "message": "Feedback submitted successfully",
        "saved_to_db": saved,
    }
