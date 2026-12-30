"""
The database connection: SQLite on a developer's machine, Postgres in production.

DATABASE_URL decides which. Clients never connect to the database themselves, they ask this
API, so the web app and the phone app always see the same reports and places.
"""

import asyncio
import logging
from datetime import datetime, timezone
from typing import AsyncGenerator, Optional
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncSession, async_sessionmaker, create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """What every table in app/models/db_models.py inherits from."""


def as_utc(value: datetime) -> datetime:
    """SQLite returns times without a zone, and Postgres with one. All of them are UTC."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _normalize_db_url(url: str) -> tuple[str, dict]:
    """
    Turns the URL that a database host gives out into one SQLAlchemy's async driver takes, and
    the connection arguments that go with it.
    """
    # Hosts such as Supabase show the address of their REST API first, and it is easily pasted
    # here by mistake. Without this the error is "Can't load plugin: https".
    if url.startswith("https://") or url.startswith("http://"):
        raise ValueError(
            f"DATABASE_URL looks like an HTTP(S) URL, not a database "
            f"connection string.  Expected something like "
            f"'postgresql://user:pass@host:5432/db', got: {url[:80]}…"
        )

    connect_args: dict = {}
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    elif url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+asyncpg://", 1)

    if url.startswith("postgresql+asyncpg://"):
        # asyncpg does not know "?sslmode=require". It has a setting of its own for TLS.
        url, _, query = url.partition("?")
        if query:
            connect_args["ssl"] = True
        # Port 6543 is Supabase's pooler, where the next statement may run on another
        # connection. A prepared statement is not known there, so none may be reused.
        if ":6543/" in url:
            connect_args["statement_cache_size"] = 0
            connect_args["prepared_statement_name_func"] = lambda: f"__tayari_{uuid4().hex}__"

    return url, connect_args


_db_url, _connect_args = _normalize_db_url(settings.database_url)

# One process serves everyone, so this is all that Tayari takes of the database. Postgres allows
# 100 connections by default. Ten seconds without a free one gives a quick 503, not a request that
# hangs. A connection is replaced after half an hour, in case the database was restarted.
_pool_args = (
    {"pool_size": 5, "max_overflow": 10, "pool_timeout": 10, "pool_recycle": 1800}
    if _db_url.startswith("postgresql")
    else {}
)

engine = create_async_engine(
    _db_url,
    echo=False,
    pool_pre_ping=True,  # replaces a connection that died while nobody used it
    connect_args=_connect_args,
    **_pool_args,
)

if _db_url.startswith("sqlite"):
    # SQLite ignores foreign keys unless told otherwise. Postgres never does, and a mistake
    # should show here before it shows there.
    @event.listens_for(engine.sync_engine, "connect")
    def _sqlite_fk_on(dbapi_conn, _record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

SessionLocal = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False,
)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    A session for a route that cannot do without the database: a 503 when it does not answer.

    The connection is opened at the first query, so that is where a failure shows. A refused
    connection is an OSError, because SQLAlchemy has nothing to wrap yet.
    """
    async with SessionLocal() as session:
        try:
            yield session
        except (OSError, SQLAlchemyError) as e:
            logger.warning(f"Database unavailable: {type(e).__name__}: {e}")
            raise HTTPException(
                status_code=503,
                detail=(
                    "The database is temporarily unavailable, so stored records "
                    "(alert history, community reports) cannot be read right now. "
                    "Hazard assessment and advisories are unaffected."
                ),
            ) from e


async def get_optional_session() -> AsyncGenerator[Optional[AsyncSession], None]:
    """
    A session for a route that works without the database, such as sending a warning.

    A failed query reaches the route, which has to handle it, handle None as well, and say so
    in its answer.
    """
    try:
        session = SessionLocal()
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Could not open a database session ({type(e).__name__}: {e})")
        yield None
        return
    async with session:
        yield session


# `create_all` makes missing tables but never missing columns, so columns that were added later
# are listed here. Each statement can run at every start: once applied it changes nothing.
_POSTGRES_UPGRADES = [
    "ALTER TABLE feedback ADD COLUMN IF NOT EXISTS kind VARCHAR(16)",
    "ALTER TABLE feedback ADD COLUMN IF NOT EXISTS contact VARCHAR(254)",
    "ALTER TABLE feedback ADD COLUMN IF NOT EXISTS context TEXT",
    "ALTER TABLE feedback ALTER COLUMN rating DROP NOT NULL",
]
_SQLITE_UPGRADES = [
    "ALTER TABLE feedback ADD COLUMN kind VARCHAR(16)",
    "ALTER TABLE feedback ADD COLUMN contact VARCHAR(254)",
    "ALTER TABLE feedback ADD COLUMN context TEXT",
]


async def _upgrade_columns() -> None:
    statements = _POSTGRES_UPGRADES if _db_url.startswith("postgresql") else _SQLITE_UPGRADES
    for statement in statements:
        try:
            async with engine.begin() as conn:
                await conn.execute(text(statement))
        except Exception as e:  # noqa: BLE001
            # SQLite has no IF NOT EXISTS here. "duplicate column" means it is done already.
            if "duplicate column" not in str(e).lower():
                logger.warning(f"   Schema upgrade skipped ({statement[:60]}…): {e}")


async def init_db() -> None:
    """
    Creates what is missing. Tries three times, because the database may be restarting too.

    Without a database the server still starts: the hazard pages work without one, and routes
    that need it answer 503.
    """
    # The tables register themselves on Base when this is imported. Not at the top, because
    # that file imports this one.
    from app.models import db_models  # noqa: F401, PLC0415

    backend = "Postgres" if "asyncpg" in _db_url else "SQLite"
    last_err = None
    for attempt in range(1, 4):
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            await _upgrade_columns()
            logger.info(f"   Database: {backend} ready ({_db_url.split('@')[-1]})")
            return
        except Exception as exc:
            last_err = exc
            wait = 2 ** attempt  # 2, 4, 8 seconds
            logger.warning(
                f"   DB init attempt {attempt}/3 failed: {exc!r}  "
                f"— retrying in {wait}s…"
            )
            await asyncio.sleep(wait)

    logger.error(
        f"   Database: {backend} UNREACHABLE after 3 attempts "
        f"({_db_url.split('@')[-1]}). Last error: {last_err!r}.  "
        f"The app will start without DB — endpoints needing it will return 503."
    )


async def close_db() -> None:
    await engine.dispose()
