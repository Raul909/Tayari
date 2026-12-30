"""
The hazard profile of a place, as the JSON that clients receive.

The home page, the assistant, "Your places" and the risk alerts all read it from here, so they
cannot disagree about a place, and they share one assessment when they ask at the same moment.
A complete profile is remembered for a few seconds and also stored, for the day a feed is down.
"""

import logging
from datetime import datetime
from typing import Optional

from app.hazards.cache import TTLCache, coalesce
from app.hazards.context import build_context
from app.hazards.engine import assess_location, fill_from_previous
from app.models.hazards import LocationHazardProfile, LocationRef
from app.services import snapshots

logger = logging.getLogger(__name__)

# Short, because the earthquakes in a profile are live.
_recent = TTLCache(ttl_seconds=45, max_entries=1024)


class FeedsUnavailable(RuntimeError):
    """The place could not be assessed at all."""


def profile_key(place: LocationRef) -> str:
    """Profiles in the production database are stored under this key: keep its form."""
    return (
        f"{place.latitude:.4f},{place.longitude:.4f}"
        f"|{place.name or ''}|{place.country or ''}|{(place.country_code or '').lower()}"
    )


async def current_profile(place: LocationRef) -> bytes:
    """The profile to show now. Raises when the place cannot be assessed."""
    key = profile_key(place)
    known = _recent.get(key)
    if known is not None:
        return known
    return await coalesce(f"profile:{key}", lambda: assess_profile(place))


async def assess_profile(place: LocationRef) -> bytes:
    """Assesses the place again, even if a recent profile is known."""
    key = profile_key(place)
    try:
        ctx = await build_context(place.latitude, place.longitude)
    except Exception as e:  # noqa: BLE001
        logger.exception(f"Context build failed at ({place.latitude}, {place.longitude}): {e}")
        raise FeedsUnavailable from e

    profile = await assess_location(place.latitude, place.longitude, place=place, ctx=ctx)
    body = profile.model_dump_json().encode()
    if not profile.partial:
        _recent.set(key, body)
        snapshots.save(f"profile:{key}", "profile", body)
        return body

    # Not remembered, so the next request tries the feed again.
    stored = await stored_profile(place)
    if stored is None:
        return body
    try:
        previous = LocationHazardProfile.model_validate_json(stored[0])
        return fill_from_previous(profile, previous).model_dump_json().encode()
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Could not merge stored profile for {key}: {e}")
        return body


async def stored_profile(place: LocationRef) -> Optional[tuple[str, datetime]]:
    """The last complete profile, and when it was stored."""
    return await snapshots.load(f"profile:{profile_key(place)}")


async def last_known_profile(place: LocationRef) -> Optional[str | bytes]:
    """The profile in memory, or else the stored one. Never asks a feed."""
    known = _recent.get(profile_key(place))
    if known is not None:
        return known
    stored = await stored_profile(place)
    return stored[0] if stored else None
