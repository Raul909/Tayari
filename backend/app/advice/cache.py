"""
Advice that has been written already, so that nobody waits for the same words twice.

Advice from the model is good for six hours. The built-in text stands in for only twenty
minutes: the model is usually back by then, and one bad minute must not cost everyone who
reads the same page better advice for hours.
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.db import SessionLocal, as_utc
from app.hazards.cache import TTLCache
from app.models.db_models import AdvisoryCacheORM
from app.models.schemas import Advisory

logger = logging.getLogger(__name__)

LIFETIME = timedelta(hours=6)
BUILT_IN_LIFETIME = timedelta(minutes=20)


class AdvisoryCache:
    """In memory, so it is empty after a restart."""

    def __init__(self) -> None:
        self._written = TTLCache(LIFETIME.total_seconds(), max_entries=1024)
        self._built_in = TTLCache(BUILT_IN_LIFETIME.total_seconds(), max_entries=512)

    def get(self, key: str):
        return self._written.get(key) or self._built_in.get(key)

    def set(self, key: str, advisory, age: timedelta = timedelta(0)) -> None:
        cache = self._written if advisory.ai_generated else self._built_in
        cache.set(key, advisory, age.total_seconds())


# The database keeps basin advice through a restart. It is only there to save time, so a problem
# with it is logged and otherwise ignored.

async def load_saved(key: str) -> Optional[tuple[Advisory, timedelta]]:
    """The advisory saved under this key, and how old it is."""
    try:
        async with SessionLocal() as session:
            row = await session.get(AdvisoryCacheORM, key)
            if row is None:
                return None
            advisory = Advisory.model_validate_json(row.advisory_json)
            return advisory, datetime.now(timezone.utc) - as_utc(row.created_at)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Advisory DB cache read failed ({e}); ignoring")
        return None


async def save(key: str, advisory: Advisory) -> None:
    try:
        async with SessionLocal() as session:
            row = await session.get(AdvisoryCacheORM, key)
            if row is None:
                row = AdvisoryCacheORM(cache_key=key)
                session.add(row)
            row.advisory_json = advisory.model_dump_json()
            row.created_at = datetime.now(timezone.utc)
            await session.commit()
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Advisory DB cache write failed ({e}); ignoring")
