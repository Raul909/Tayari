"""
Tayari's own sign-in: password hashing, session tokens, and the FastAPI
dependencies that turn a request into a user.

Why not a JWT: a session here is a row in Tayari's database, so signing out,
changing a password or deleting an account takes effect at once on every
device. Every authenticated route loads the user's profile from the database
anyway, so the one indexed lookup a session costs is not extra work in practice.

Tokens are opaque random strings (`tys_…`). The database keeps only their
SHA-256, so someone who reads a backup cannot sign in as anyone.
"""

import asyncio
import base64
import hashlib
import hmac
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_session
from app.models.db_models import UserProfileORM, UserSessionORM

logger = logging.getLogger(__name__)

TOKEN_PREFIX = "tys_"

# scrypt cost. n=2**14, r=8 takes ~40 ms and 16 MB on one core — slow enough to
# make guessing expensive, cheap enough that a burst of sign-ins on a shared
# two-core box does not stall everything else.
_SCRYPT_N, _SCRYPT_R, _SCRYPT_P, _SCRYPT_LEN = 2**14, 8, 1, 32


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _hash_password_sync(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode(), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P,
        dklen=_SCRYPT_LEN, maxmem=64 * 1024 * 1024,
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${_b64(salt)}${_b64(digest)}"


def _verify_password_sync(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = _unb64(digest)
        actual = hashlib.scrypt(
            password.encode(), salt=_unb64(salt), n=int(n), r=int(r), p=int(p),
            dklen=len(expected), maxmem=64 * 1024 * 1024,
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


async def hash_password(password: str) -> str:
    return await asyncio.to_thread(_hash_password_sync, password)


async def verify_password(password: str, stored: Optional[str]) -> bool:
    # With no stored hash, still spend the same time hashing, so a response's
    # timing does not reveal whether an email has an account.
    if not stored:
        await asyncio.to_thread(_hash_password_sync, password)
        return False
    return await asyncio.to_thread(_verify_password_sync, password, stored)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: datetime) -> datetime:
    # SQLite hands back naive datetimes; Postgres aware ones. Compare as UTC.
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


async def create_session(session: AsyncSession, user_id: str, user_agent: Optional[str]) -> tuple[str, datetime]:
    """Open a session for a user and return (token, expires_at). Caller commits."""
    token = TOKEN_PREFIX + secrets.token_urlsafe(32)
    now = _now()
    expires = now + timedelta(days=settings.session_days)
    session.add(UserSessionORM(
        token_hash=token_hash(token),
        user_id=user_id,
        created_at=now,
        last_used_at=now,
        expires_at=expires,
        user_agent=(user_agent or "")[:200] or None,
    ))
    return token, expires


def get_token_from_request(request: Request) -> Optional[str]:
    """The bearer token, if the request carries one of ours."""
    header = request.headers.get("Authorization") or ""
    if not header.startswith("Bearer "):
        return None
    token = header[7:].strip()
    return token if token.startswith(TOKEN_PREFIX) else None


async def _resolve(request: Request, session: AsyncSession) -> Optional[UserProfileORM]:
    token = get_token_from_request(request)
    if not token:
        return None
    row = await session.get(UserSessionORM, token_hash(token))
    if row is None:
        return None
    now = _now()
    if _aware(row.expires_at) <= now:
        await session.delete(row)
        await session.commit()
        return None
    user = await session.get(UserProfileORM, row.user_id)
    if user is None:
        return None
    # Sliding expiry, written at most once a day so reads stay reads.
    if now - _aware(row.last_used_at) > timedelta(days=1):
        row.last_used_at = now
        row.expires_at = now + timedelta(days=settings.session_days)
        await session.commit()
    request.state.session_token_hash = row.token_hash
    return user


async def get_current_user(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> UserProfileORM:
    """The signed-in user, or 401."""
    user = await _resolve(request, session)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in to use this.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def get_optional_user(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> Optional[UserProfileORM]:
    """
    The signed-in user, or None for a guest.

    Also None when the database cannot be reached: the routes that use this
    (sending a warning, asking the assistant) must keep working for everyone,
    and treating the person as a guest for one request is the right degradation.
    """
    if get_token_from_request(request) is None:
        return None
    try:
        return await _resolve(request, session)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Session lookup failed ({type(e).__name__}: {e}); treating as guest")
        try:
            await session.rollback()
        except Exception:  # noqa: BLE001
            pass
        return None
