"""
The current level at a list of places, cheaply.

Used by the "Your places" list (each place with its level) and by risk-rise
notifications. Reads the profile already in memory, then the last stored one,
and only assesses a place nobody has looked at recently.
"""

import asyncio
import json
import logging
from typing import Optional

logger = logging.getLogger(__name__)

LEVEL_RANK = {"LOW": 0, "MODERATE": 1, "HIGH": 2, "EXTREME": 3}


def profile_key(lat: float, lon: float, name: Optional[str], country: Optional[str], cc: Optional[str]) -> str:
    # The same key the /api/hazards route caches and stores profiles under.
    return f"{lat:.4f},{lon:.4f}|{name or ''}|{country or ''}|{(cc or '').lower()}"


def place_id(lat: float, lon: float) -> str:
    """A stable id for a place across clients: its coordinates to ~11 m."""
    return f"{round(float(lat), 4)},{round(float(lon), 4)}"


def summarise(raw: str | bytes) -> Optional[dict]:
    try:
        prof = json.loads(raw)
    except (ValueError, TypeError):
        return None
    hazards = prof.get("hazards") or []
    top = hazards[0] if hazards else {}
    return {
        "level": prof.get("overall_risk", "LOW"),
        "top_hazard": top.get("hazard"),
        "top_label": top.get("label"),
        "headline": prof.get("headline", ""),
        "checked_at": prof.get("generated_at"),
    }


async def status_for(place: dict, assess_missing: bool = True) -> Optional[dict]:
    from app.routers.hazards import _assess_to_json, _profile_cache
    from app.services import snapshots

    lat, lon = float(place["latitude"]), float(place["longitude"])
    name, country, cc = place.get("name"), place.get("country"), place.get("country_code")
    key = profile_key(lat, lon, name, country, cc)
    raw = _profile_cache.get(key)
    if raw is None:
        stored = await snapshots.load(f"profile:{key}")
        raw = stored[0] if stored else None
    if raw is None and assess_missing:
        try:
            raw = await _assess_to_json(lat, lon, name, country, cc, key)
        except Exception as e:  # noqa: BLE001
            logger.info(f"Place status: could not assess {key}: {type(e).__name__}")
            return None
    return summarise(raw) if raw is not None else None


async def statuses(places: list[dict], assess_missing: bool = True) -> list[dict]:
    gate = asyncio.Semaphore(2)

    async def one(p):
        async with gate:
            s = await status_for(p, assess_missing)
        return {"id": place_id(p["latitude"], p["longitude"]), "name": p.get("name"), **(s or {"level": None})}

    return await asyncio.gather(*(one(p) for p in places))
