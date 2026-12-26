"""
Background upkeep, run inside the API process (it is always on now).

Every 20 minutes:
  - refresh the hazard profile of every place a signed-in user follows, so
    those places always have a recent last-known-good copy in the database,
    ready for when a feed is down or the person opens the app on a bad network;
  - every few hours, drop what has expired: sessions, reset links, and
    snapshots nobody has refreshed in a month.

Deliberately gentle: two assessments at a time and a cap on places per round,
because the box is shared and the upstream feeds are free services.
"""

import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import delete, select

from app.db import SessionLocal
from app.models.db_models import PasswordResetORM, SavedPlaceORM, UserSessionORM

logger = logging.getLogger(__name__)

ROUND_SECONDS = 20 * 60
PLACES_PER_ROUND = 100
PRUNE_EVERY_ROUNDS = 8  # ~4 hours


# The example places on the web app's first screen. Most first-time visitors
# tap one of these, so they are kept warm: a cold assessment takes ten seconds
# or more, which is a poor first impression of a warning service.
EXAMPLE_PLACES = [
    (4.74, 45.2, "Beledweyne", "Somalia", "so"),
    (-1.2864, 36.8172, "Nairobi", "Kenya", "ke"),
    (-6.2088, 106.8456, "Jakarta", "Indonesia", "id"),
    (14.5995, 120.9842, "Manila", "Philippines", "ph"),
    (40.8518, 14.2681, "Naples", "Italy", "it"),
]


async def _refresh_followed_places() -> int:
    from app.routers.hazards import _assess_to_json

    async with SessionLocal() as session:
        rows = (await session.execute(
            select(SavedPlaceORM.latitude, SavedPlaceORM.longitude, SavedPlaceORM.name,
                   SavedPlaceORM.country, SavedPlaceORM.country_code)
            .distinct().limit(PLACES_PER_ROUND)
        )).all()
    rows = list(EXAMPLE_PLACES) + [tuple(r) for r in rows]
    # Places guests asked to be notified about need fresh levels too.
    from app.services import push

    for p in (await push.guest_places())[:PLACES_PER_ROUND]:
        rows.append((p["latitude"], p["longitude"], p.get("name"), p.get("country"), p.get("country_code")))
    rows = list(dict.fromkeys(rows))

    gate = asyncio.Semaphore(2)

    async def one(lat, lon, name, country, cc):
        key = f"{lat:.4f},{lon:.4f}|{name or ''}|{country or ''}|{(cc or '').lower()}"
        async with gate:
            try:
                await _assess_to_json(lat, lon, name, country, cc, key)
                return 1
            except Exception as e:  # noqa: BLE001
                logger.info(f"Followed-place refresh skipped {key}: {type(e).__name__}")
                return 0

    done = await asyncio.gather(*(one(*r) for r in rows))
    return sum(done)


async def _prune() -> None:
    from app.services import snapshots

    now = datetime.now(timezone.utc)
    async with SessionLocal() as session:
        await session.execute(delete(UserSessionORM).where(UserSessionORM.expires_at < now))
        await session.execute(delete(PasswordResetORM).where(PasswordResetORM.expires_at < now))
        await session.commit()
    removed = await snapshots.prune(max_age_days=30)
    if removed:
        logger.info(f"Pruned {removed} stale snapshots")
    from app.services import speech

    clips = await asyncio.to_thread(speech.prune)
    if clips:
        logger.info(f"Pruned {clips} old speech clips")


async def maintenance_loop() -> None:
    # Let startup traffic and the feed warm-up go first.
    await asyncio.sleep(90)
    rounds = 0
    while True:
        try:
            refreshed = await _refresh_followed_places()
            if refreshed:
                logger.info(f"Refreshed {refreshed} followed places")
            from app.services import push

            await push.check_all()
            if rounds % PRUNE_EVERY_ROUNDS == 0:
                await _prune()
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Maintenance round failed: {type(e).__name__}: {e}")
        rounds += 1
        await asyncio.sleep(ROUND_SECONDS)
