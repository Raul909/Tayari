"""
Last-known-good answers, kept in Tayari's database.

Every public read that depends on outside feeds (a hazard profile, the live
event list, a place search) stores its last good answer here. When a feed is
down or the process has just restarted with empty memory caches, the API
answers from the stored copy instead of failing — and says so with an
`X-Tayari-Snapshot` header and the data's own `generated_at`, so old data is
never mistaken for new.

Writes happen in the background and at most once per key per `min_interval`
seconds, so a popular place does not turn into a write per request.
"""

import asyncio
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import delete

from app.db import SessionLocal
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
        # Losing a snapshot costs only a fallback that might have been needed
        # later; it must never cost the response that produced it.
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
            stored = row.stored_at if row.stored_at.tzinfo else row.stored_at.replace(tzinfo=timezone.utc)
            return row.body, stored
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
