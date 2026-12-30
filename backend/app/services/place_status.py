"""
The current level at a place, for lists of places and for risk alerts.

It reads the last known profile, and assesses only a place that nobody has looked at yet.
"""

import asyncio
import json
import logging
from typing import Optional

from app.models.db_models import SavedPlaceORM
from app.models.hazards import LocationRef
from app.services import profiles

logger = logging.getLogger(__name__)

# As many places as one person can follow, signed in or not.
MAX_PLACES = 25


def place_id(latitude: float, longitude: float) -> str:
    """The same id for a place in every client: its coordinates to about 11 m."""
    return f"{round(float(latitude), 4)},{round(float(longitude), 4)}"


def saved_location(row: SavedPlaceORM) -> LocationRef:
    return LocationRef(
        latitude=row.latitude, longitude=row.longitude, name=row.name,
        country=row.country, country_code=row.country_code,
    )


async def status_of(place: LocationRef, assess_missing: bool = True) -> Optional[dict]:
    """The level and the hazard behind it, or None when they are not known."""
    known = await profiles.last_known_profile(place)
    if known is None and assess_missing:
        try:
            known = await profiles.assess_profile(place)
        except Exception as e:  # noqa: BLE001
            logger.info(f"Place status: could not assess {profiles.profile_key(place)}: {type(e).__name__}")
    return None if known is None else _summary(known)


def _summary(profile_json: str | bytes) -> Optional[dict]:
    try:
        profile = json.loads(profile_json)
    except ValueError:
        return None
    hazards = profile.get("hazards")
    top = hazards[0] if hazards else {}
    return {
        "level": profile.get("overall_risk", "LOW"),
        "top_hazard": top.get("hazard"),
        "top_label": top.get("label"),
        "headline": profile.get("headline", ""),
        "checked_at": profile.get("generated_at"),
    }


async def statuses(places: list[LocationRef]) -> list[dict]:
    """The status of each place, two at a time so that a long list stays gentle on the feeds."""
    gate = asyncio.Semaphore(2)

    async def one(place: LocationRef) -> dict:
        async with gate:
            status = await status_of(place)
        return {
            "id": place_id(place.latitude, place.longitude),
            "name": place.name,
            **(status or {"level": None}),
        }

    return await asyncio.gather(*(one(place) for place in places))
