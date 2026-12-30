"""
What the server does by itself, between requests.

Every 20 minutes it assesses the places that people follow, so that each has a recent profile
stored for the day a feed is down, and sends the risk alerts. Every few hours it deletes what
has expired. It goes slowly on purpose: the feeds are free services, and the server is shared.
"""

import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import delete, select

from app.db import SessionLocal
from app.hazards.feeds.earthquakes import fetch_month_catalog
from app.hazards.feeds.eruptions import fetch_eruptions
from app.models.db_models import PasswordResetORM, SavedPlaceORM, UserSessionORM
from app.models.hazards import LocationRef
from app.services import profiles, push, snapshots, speech

logger = logging.getLogger(__name__)

# The feeds that are warmed up at start-up, and the first visitors, go first.
FIRST_ROUND_AFTER_SECONDS = 90
ROUND_SECONDS = 20 * 60
PLACES_PER_ROUND = 100
PRUNE_EVERY_ROUNDS = 8  # about 4 hours

# The examples on the first screen of the web app. Most new visitors tap one, and a first
# assessment takes ten seconds: too long for somebody's first look at a warning service.
EXAMPLE_PLACES = [
    (4.74, 45.2, "Beledweyne", "Somalia", "so"),
    (-1.2864, 36.8172, "Nairobi", "Kenya", "ke"),
    (-6.2088, 106.8456, "Jakarta", "Indonesia", "id"),
    (14.5995, 120.9842, "Manila", "Philippines", "ph"),
    (40.8518, 14.2681, "Naples", "Italy", "it"),
]


async def warm_feeds() -> None:
    """
    Fetch the two lists that every assessment needs and that are the same for every place, so
    that the first visitor does not wait for them.
    """
    results = await asyncio.gather(
        fetch_month_catalog(), fetch_eruptions(), return_exceptions=True
    )
    failed = [r for r in results if isinstance(r, Exception)]
    if failed:
        logger.warning(f"Feed warm-up incomplete: {failed}")


async def maintenance_loop() -> None:
    await asyncio.sleep(FIRST_ROUND_AFTER_SECONDS)
    rounds = 0
    while True:
        try:
            refreshed = await _refresh_followed_places()
            if refreshed:
                logger.info(f"Refreshed {refreshed} followed places")
            await push.check_all()
            if rounds % PRUNE_EVERY_ROUNDS == 0:
                await _prune()
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Maintenance round failed: {type(e).__name__}: {e}")
        rounds += 1
        await asyncio.sleep(ROUND_SECONDS)


async def _refresh_followed_places() -> int:
    """Assess every followed place again, and return how many of them worked."""
    gate = asyncio.Semaphore(2)

    async def refresh(place: LocationRef) -> bool:
        async with gate:
            try:
                await profiles.assess_profile(place)
                return True
            except Exception as e:  # noqa: BLE001
                key = profiles.profile_key(place)
                logger.info(f"Followed-place refresh skipped {key}: {type(e).__name__}")
                return False

    return sum(await asyncio.gather(*(refresh(place) for place in await _followed_places())))


async def _followed_places() -> list[LocationRef]:
    """The examples, the saved places of accounts, and those of guests with alerts on. No doubles."""
    columns = (
        SavedPlaceORM.latitude, SavedPlaceORM.longitude, SavedPlaceORM.name,
        SavedPlaceORM.country, SavedPlaceORM.country_code,
    )
    async with SessionLocal() as session:
        saved = (await session.execute(select(*columns).distinct().limit(PLACES_PER_ROUND))).all()
    guests = [
        (place.latitude, place.longitude, place.name, place.country, place.country_code)
        for place in (await push.guest_places())[:PLACES_PER_ROUND]
    ]
    return [
        LocationRef(latitude=lat, longitude=lon, name=name, country=country, country_code=code)
        for lat, lon, name, country, code in dict.fromkeys(
            EXAMPLE_PLACES + [tuple(row) for row in saved] + guests
        )
    ]


async def _prune() -> None:
    now = datetime.now(timezone.utc)
    async with SessionLocal() as session:
        await session.execute(delete(UserSessionORM).where(UserSessionORM.expires_at < now))
        await session.execute(delete(PasswordResetORM).where(PasswordResetORM.expires_at < now))
        await session.commit()
    removed = await snapshots.prune(max_age_days=30)
    if removed:
        logger.info(f"Pruned {removed} stale snapshots")
    clips = await asyncio.to_thread(speech.prune)
    if clips:
        logger.info(f"Pruned {clips} old speech clips")
