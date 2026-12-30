"""
Tayari's own sign-in: passwords, sessions, and finding out who a request is from.

A session is a random token, and the database keeps only its SHA-256, so a stolen backup signs
nobody in. It is a row rather than a JWT, so signing out, a new password or a deleted account
works at once on every device.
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
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import as_utc, get_session
from app.models.db_models import UserCredentialORM, UserProfileORM, UserSessionORM

logger = logging.getLogger(__name__)

TOKEN_PREFIX = "tys_"

# About 40 ms and 16 MB for each password: slow for somebody who guesses, and fast enough
# that a burst of sign-ins does not hold up everything else on the server.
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
    # Without an account it still takes the same time, so nobody can tell from the wait whether
    # an email has one.
    if not stored:
        await asyncio.to_thread(_hash_password_sync, password)
        return False
    return await asyncio.to_thread(_verify_password_sync, password, stored)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def create_session(session: AsyncSession, user_id: str, user_agent: Optional[str]) -> tuple[str, datetime]:
    """The token of a new session and when it ends. The caller commits."""
    token = TOKEN_PREFIX + secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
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
    """The token, if the request carries one of ours."""
    header = request.headers.get("Authorization") or ""
    if not header.startswith("Bearer "):
        return None
    token = header[7:].strip()
    return token if token.startswith(TOKEN_PREFIX) else None


async def signed_in_user(request: Request, session: AsyncSession) -> Optional[UserProfileORM]:
    """Whose session the request carries, if any. Raises when the database does not answer."""
    token = get_token_from_request(request)
    if not token:
        return None
    row = await session.get(UserSessionORM, token_hash(token))
    if row is None:
        return None
    now = datetime.now(timezone.utc)
    if as_utc(row.expires_at) <= now:
        await session.delete(row)
        await session.commit()
        return None
    user = await session.get(UserProfileORM, row.user_id)
    if user is None:
        return None
    # Every day of use makes the session last longer. Written once a day, not on every request.
    if now - as_utc(row.last_used_at) > timedelta(days=1):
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
    user = await signed_in_user(request, session)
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

    Also None when the database does not answer. A warning or a question to the assistant has
    to work for everyone, so for this one request the person is a guest.
    """
    if get_token_from_request(request) is None:
        return None
    try:
        return await signed_in_user(request, session)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Session lookup failed ({type(e).__name__}: {e}); treating as guest")
        try:
            await session.rollback()
        except Exception:  # noqa: BLE001
            pass
        return None


async def email_of(session: AsyncSession, user_id: str) -> Optional[str]:
    account = await session.get(UserCredentialORM, user_id)
    return account.email if account else None
