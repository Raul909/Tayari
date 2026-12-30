"""
The last good answer to each public question, kept in the database.

When a feed is down, or the server has just started with nothing in memory, people get the
stored answer instead of an error. It is marked with an `X-Tayari-Snapshot` header and keeps its
own `generated_at`, so old data is never taken for new.

A popular place is written once per `min_interval`, not once per visitor.
"""

import asyncio
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import delete

from app.db import SessionLocal, as_utc
from app.models.db_models import SnapshotORM

logger = logging.getLogger(__name__)

_last_write: dict[str, float] = {}
_pending: set[asyncio.Task] = set()
_MAX_TRACKED = 20000


async def _write(key: str, kind: str, body: str) -> None:
    try:
        async with SessionLocal() as session:
            await session.merge(SnapshotORM(
                key=key, kind=kind, body=body, stored_at=datetime.now(timezone.utc),
            ))
            await session.commit()
    except Exception as e:  # noqa: BLE001
        # Only the fallback is lost. The answer itself has already gone out.
        _last_write.pop(key, None)
        logger.warning(f"Snapshot write failed for {kind} ({type(e).__name__}: {e})")


def save(key: str, kind: str, body: bytes | str, min_interval: float = 120) -> None:
    """Store `body` as the latest good answer for `key`, in the background."""
    now = time.monotonic()
    if now - _last_write.get(key, -1e9) < min_interval:
        return
    if len(_last_write) > _MAX_TRACKED:
        _last_write.clear()
    _last_write[key] = now
    text = body.decode() if isinstance(body, bytes) else body
    task = asyncio.ensure_future(_write(key[:255], kind, text))
    _pending.add(task)
    task.add_done_callback(_pending.discard)


async def load(key: str) -> Optional[tuple[str, datetime]]:
    """The stored answer for `key` and when it was stored, or None."""
    try:
        async with SessionLocal() as session:
            row = await session.get(SnapshotORM, key[:255])
            if row is None:
                return None
            return row.body, as_utc(row.stored_at)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Snapshot read failed ({type(e).__name__}: {e})")
        return None


async def prune(max_age_days: int = 30) -> int:
    """Delete snapshots nobody has refreshed in `max_age_days`. Returns rows removed."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
    async with SessionLocal() as session:
        result = await session.execute(delete(SnapshotORM).where(SnapshotORM.stored_at < cutoff))
        await session.commit()
        return result.rowcount or 0
