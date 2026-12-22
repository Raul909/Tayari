"""
Accounts: register, sign in, sign out, change or reset a password, delete.

Every response that signs someone in returns the same shape —
`{token, expires_at, user}` — so the web and phone apps handle one case.
Error messages never say whether an email has an account.
"""

import logging
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_session
from app.limiter import limiter
from app.models.db_models import (
    ChatMemoryORM, PasswordResetORM, SavedBasinORM, SavedPlaceORM,
    UserCredentialORM, UserPrefsORM, UserProfileORM, UserSessionORM,
)
from app.models.schemas import Language, UserRole, canonical_language
from app.services.auth import (
    create_session, get_current_user, hash_password, token_hash, verify_password,
)
from app.services.mailer import send_email

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth", tags=["Auth"])

_EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
RESET_MINUTES = 30


class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)


class Registration(Credentials):
    password: str = Field(min_length=8, max_length=128)
    display_name: Optional[str] = Field(default=None, max_length=120)
    preferred_role: Optional[UserRole] = None
    preferred_language: Optional[Language] = None


class PasswordChange(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class ForgotPassword(BaseModel):
    email: str = Field(max_length=254)


class ResetPassword(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: str = Field(min_length=8, max_length=128)


class AccountDeletion(BaseModel):
    password: str = Field(max_length=128)


def _normalise_email(email: str) -> str:
    email = email.strip().lower()
    if not _EMAIL.match(email):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")
    return email


def account_view(user: UserProfileORM, email: Optional[str]) -> dict:
    return {
        "id": user.id,
        "email": email,
        "display_name": user.display_name,
        "preferred_role": user.preferred_role,
        "preferred_language": canonical_language(user.preferred_language),
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


async def _email_of(session: AsyncSession, user_id: str) -> Optional[str]:
    cred = await session.get(UserCredentialORM, user_id)
    return cred.email if cred else None


async def _signed_in(session: AsyncSession, request: Request, user: UserProfileORM, email: str) -> dict:
    token, expires = await create_session(session, user.id, request.headers.get("user-agent"))
    await session.commit()
    await session.refresh(user)
    return {"token": token, "expires_at": expires.isoformat(), "user": account_view(user, email)}


@router.post("/register", status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute;30/hour")
async def register(request: Request, body: Registration, session: AsyncSession = Depends(get_session)):
    email = _normalise_email(body.email)
    existing = await session.scalar(select(UserCredentialORM).where(UserCredentialORM.email == email))
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists. Sign in instead.",
        )

    user = UserProfileORM(
        id=str(uuid.uuid4()),
        display_name=(body.display_name or "").strip() or email.split("@")[0],
        preferred_role=(body.preferred_role or UserRole.GENERAL).value,
        preferred_language=(body.preferred_language or Language.ENGLISH).value,
    )
    password_hash = await hash_password(body.password)
    try:
        # Profile first, then the credential that references it: the two have
        # no ORM relationship, so the flush order is ours to get right, and
        # Postgres enforces the foreign key even though SQLite does not.
        session.add(user)
        await session.flush()
        session.add(UserCredentialORM(user_id=user.id, email=email, password_hash=password_hash))
        await session.flush()
    except IntegrityError as e:
        await session.rollback()
        # Two registrations for one email racing each other: the unique index
        # caught the second. Anything else is a real fault, not a duplicate.
        if await session.scalar(select(UserCredentialORM).where(UserCredentialORM.email == email)):
            raise HTTPException(status_code=409, detail="An account with this email already exists. Sign in instead.")
        logger.error(f"Registration failed: {e.orig!r}")
        raise HTTPException(status_code=500, detail="Could not create the account. Please try again.")
    logger.info("New account registered")
    return await _signed_in(session, request, user, email)


@router.post("/login")
@limiter.limit("10/minute;60/hour")
async def login(request: Request, body: Credentials, session: AsyncSession = Depends(get_session)):
    email = body.email.strip().lower()
    cred = await session.scalar(select(UserCredentialORM).where(UserCredentialORM.email == email))
    if not await verify_password(body.password, cred.password_hash if cred else None) or cred is None:
        raise HTTPException(status_code=401, detail="That email and password don't match an account.")
    user = await session.get(UserProfileORM, cred.user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="That email and password don't match an account.")
    return await _signed_in(session, request, user, email)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    user: UserProfileORM = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    th = getattr(request.state, "session_token_hash", None)
    if th:
        await session.execute(delete(UserSessionORM).where(UserSessionORM.token_hash == th))
        await session.commit()


@router.get("/session")
async def current_session(
    user: UserProfileORM = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Who the token belongs to. The apps call this on start to confirm a stored sign-in."""
    return {"user": account_view(user, await _email_of(session, user.id))}


@router.post("/password")
@limiter.limit("5/minute")
async def change_password(
    request: Request,
    body: PasswordChange,
    user: UserProfileORM = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Change the password and sign out every other device."""
    cred = await session.get(UserCredentialORM, user.id)
    if cred is None or not await verify_password(body.current_password, cred.password_hash):
        raise HTTPException(status_code=403, detail="Your current password is not correct.")
    cred.password_hash = await hash_password(body.new_password)
    cred.password_changed_at = datetime.now(timezone.utc)
    keep = getattr(request.state, "session_token_hash", None)
    await session.execute(
        delete(UserSessionORM)
        .where(UserSessionORM.user_id == user.id)
        .where(UserSessionORM.token_hash != keep)
    )
    await session.commit()
    return {"ok": True}


@router.get("/capabilities")
async def capabilities():
    """What the sign-in flow can offer right now (the apps hide what is off)."""
    return {"password_reset_email": settings.smtp_configured}


@router.post("/forgot", status_code=status.HTTP_202_ACCEPTED)
@limiter.limit("3/minute;10/hour")
async def forgot_password(request: Request, body: ForgotPassword, session: AsyncSession = Depends(get_session)):
    """
    Email a reset link. Always answers the same way whether or not the email
    has an account, so this cannot be used to discover who is registered.
    """
    if not settings.smtp_configured:
        raise HTTPException(
            status_code=503,
            detail="Password reset by email isn't available yet. Contact support to recover your account.",
        )
    email = body.email.strip().lower()
    cred = await session.scalar(select(UserCredentialORM).where(UserCredentialORM.email == email))
    if cred is not None:
        token = secrets.token_urlsafe(32)
        session.add(PasswordResetORM(
            token_hash=token_hash(token),
            user_id=cred.user_id,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=RESET_MINUTES),
        ))
        await session.commit()
        link = f"{settings.app_url.rstrip('/')}/reset-password?token={token}"
        await send_email(
            email,
            "Reset your Tayari password",
            (
                "Someone asked to reset the password for this Tayari account.\n\n"
                f"Open this link within {RESET_MINUTES} minutes to choose a new password:\n{link}\n\n"
                "If it wasn't you, ignore this email. Your password stays the same."
            ),
        )
    return {"message": "If that email has an account, a reset link is on its way."}


@router.post("/reset")
@limiter.limit("5/minute")
async def reset_password(request: Request, body: ResetPassword, session: AsyncSession = Depends(get_session)):
    """Set a new password from an emailed link. Signs out every device, then signs this one in."""
    row = await session.get(PasswordResetORM, token_hash(body.token))
    now = datetime.now(timezone.utc)
    expires = row.expires_at if row and row.expires_at.tzinfo else (row.expires_at.replace(tzinfo=timezone.utc) if row else None)
    if row is None or row.used_at is not None or expires <= now:
        raise HTTPException(status_code=400, detail="This reset link has expired or was already used. Ask for a new one.")
    cred = await session.get(UserCredentialORM, row.user_id)
    user = await session.get(UserProfileORM, row.user_id)
    if cred is None or user is None:
        raise HTTPException(status_code=400, detail="This reset link has expired or was already used. Ask for a new one.")
    cred.password_hash = await hash_password(body.new_password)
    cred.password_changed_at = now
    row.used_at = now
    await session.execute(delete(UserSessionORM).where(UserSessionORM.user_id == user.id))
    return await _signed_in(session, request, user, cred.email)


@router.delete("/account", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("3/minute")
async def delete_account(
    request: Request,
    body: AccountDeletion,
    user: UserProfileORM = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Delete the account and everything stored for it. Community reports stay (they are public and unsigned)."""
    cred = await session.get(UserCredentialORM, user.id)
    if cred is None or not await verify_password(body.password, cred.password_hash):
        raise HTTPException(status_code=403, detail="Your password is not correct.")
    uid = user.id
    for model, column in (
        (UserSessionORM, UserSessionORM.user_id),
        (PasswordResetORM, PasswordResetORM.user_id),
        (SavedPlaceORM, SavedPlaceORM.user_id),
        (SavedBasinORM, SavedBasinORM.user_id),
        (UserPrefsORM, UserPrefsORM.user_id),
        (ChatMemoryORM, ChatMemoryORM.user_id),
        (UserCredentialORM, UserCredentialORM.user_id),
    ):
        await session.execute(delete(model).where(column == uid))
    await session.execute(delete(UserProfileORM).where(UserProfileORM.id == uid))
    await session.commit()
    logger.info("Account deleted")
