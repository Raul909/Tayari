"""
The location-first API.

Everything in Tayari's original API was keyed on `basin_id`, which meant the
product could only answer questions about eight places. These endpoints are
keyed on a coordinate instead, so the question becomes "what threatens where I
am standing?" — which is the question people actually have.

The basin endpoints are untouched and still served. They remain the more
trustworthy answer for the places they cover, because those thresholds are
calibrated against real floods; this is the broader, shallower layer around them.
"""

import json
import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Path, Query, Request
from fastapi.responses import Response

from app.hazards import feeds
from app.hazards.advisory import generate_hazard_advisory, sms_text
from app.hazards.cache import TTLCache, coalesce
from app.hazards.context import build_context
from app.hazards.engine import assess_location, fill_from_previous, global_events
from app.hazards.registry import catalog
from app.limiter import limiter
from app.models.hazards import (
    HazardType,
    LocationHazardProfile,
    LocationRef,
    PlaceResult,
)
from app.models.schemas import Language, UserRole
from app.services import snapshots, speech

logger = logging.getLogger(__name__)
router = APIRouter()

# Finished profiles, as the JSON bytes that go on the wire. The feed caches below
# this already make a repeat assessment cheap in network terms; this makes it
# cheap in CPU terms too, which is the scarcer resource on a 0.1-vCPU instance —
# running nine assessors and serialising the result costs more than reading a
# cached bundle. Short-lived, because the earthquake half of a profile is live.
_profile_cache = TTLCache(ttl_seconds=45, max_entries=1024)


def _from_snapshot(body: str, stored_at: datetime) -> Response:
    """
    A stored answer, served because the live one could not be produced. The
    header tells clients (and the cache middleware) it is a fallback; the body
    keeps its own `generated_at`, which is what every screen shows as its age.
    """
    return Response(
        content=body,
        media_type="application/json",
        headers={"X-Tayari-Snapshot": stored_at.isoformat()},
    )


def _validate_coords(latitude: float, longitude: float) -> None:
    if not (-90.0 <= latitude <= 90.0):
        raise HTTPException(status_code=422, detail="latitude must be between -90 and 90")
    if not (-180.0 <= longitude <= 180.0):
        raise HTTPException(status_code=422, detail="longitude must be between -180 and 180")


# ─── Hazard catalog ───────────────────────────────────────────────────────────


@router.get("/hazards/types")
async def hazard_types():
    """
    Every hazard Tayari can assess, with its data sources.

    Served as an endpoint rather than hard-coded in the client so that the list
    of sources a user sees can never drift from the list the backend actually
    queries.
    """
    return {"hazards": catalog()}


# ─── Location assessment ──────────────────────────────────────────────────────


@router.get("/hazards", response_model=LocationHazardProfile)
@limiter.limit("30/minute")
async def assess(
    request: Request,
    lat: float = Query(..., description="Latitude, -90 to 90"),
    lon: float = Query(..., description="Longitude, -180 to 180"),
    name: Optional[str] = Query(None, description="Place name, if the caller has one"),
    country: Optional[str] = Query(None),
    country_code: Optional[str] = Query(None, max_length=2),
):
    """
    Assess every hazard at a location.

    Roughly seven upstream calls on a cold coordinate, gathered concurrently and
    then cached at tiers matched to how fast each feed's truth moves — so a
    repeat visit to the same place is close to free, while an earthquake feed
    three minutes old is never served as current.

    Turning a coordinate into a place name is the client's job: the free
    reverse-geocoding services are browser-only by licence (BigDataCloud's
    returns HTTP 402 to any server-side caller, which is exactly how this was
    found — it worked in local development and failed in production). Pass
    `name` if you have one; every score is computed from the coordinates
    regardless.
    """
    _validate_coords(lat, lon)

    key = f"{lat:.4f},{lon:.4f}|{name or ''}|{country or ''}|{(country_code or '').lower()}"
    body = _profile_cache.get(key)
    if body is None:
        try:
            # Everyone asking about the same place at the same moment shares
            # one assessment — see `coalesce`.
            body = await coalesce(
                f"profile:{key}",
                lambda: _assess_to_json(lat, lon, name, country, country_code, key),
            )
        except Exception as e:
            # The feeds are down or the assessment broke: the last good profile
            # for this place, clearly dated, beats an error screen.
            stored = await snapshots.load(f"profile:{key}")
            if stored:
                logger.warning(f"Serving stored profile for {key} ({type(e).__name__})")
                return _from_snapshot(*stored)
            raise
    return Response(content=body, media_type="application/json")


async def _assess_to_json(
    lat: float,
    lon: float,
    name: Optional[str],
    country: Optional[str],
    country_code: Optional[str],
    key: str,
) -> bytes:
    place = LocationRef(
        latitude=lat, longitude=lon, name=name, country=country, country_code=country_code
    )

    # Naming a coordinate is the client's job — see the docstring. Everything
    # here is computed from the numbers, so an unnamed location is fully
    # assessed; it just renders as coordinates.
    try:
        ctx = await build_context(lat, lon)
    except Exception as e:  # noqa: BLE001
        logger.exception(f"Context build failed at ({lat}, {lon}): {e}")
        raise HTTPException(status_code=502, detail="Hazard data feeds are unavailable")

    profile = await assess_location(lat, lon, place=place, ctx=ctx)
    body = profile.model_dump_json().encode()
    # A profile assembled while a feed was down is served, but not kept: the
    # next request should try the feed again rather than inherit the gap.
    if not profile.partial:
        _profile_cache.set(key, body)
        snapshots.save(f"profile:{key}", "profile", body)
        return body
    # A feed was down, so some hazards are missing. Put each one back from the
    # last complete profile for this place, marked as last-known — see
    # `fill_from_previous`.
    stored = await snapshots.load(f"profile:{key}")
    if stored:
        try:
            previous = LocationHazardProfile.model_validate_json(stored[0])
            return fill_from_previous(profile, previous).model_dump_json().encode()
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Could not merge stored profile for {key}: {e}")
    return body


@router.get("/hazards/{hazard}/advisory")
@limiter.limit("20/minute")
async def hazard_advisory(
    request: Request,
    hazard: HazardType,
    lat: float = Query(...),
    lon: float = Query(...),
    name: Optional[str] = Query(None),
    country: Optional[str] = Query(None),
    country_code: Optional[str] = Query(None, max_length=2),
    role: UserRole = Query(UserRole.GENERAL),
    language: Language = Query(Language.ENGLISH),
):
    """
    An AI advisory for one hazard at one location, in one language.

    Split from the profile endpoint on purpose. Generating nine advisories in
    nine languages for every page view would burn the LLM quota within minutes
    and make the profile slow for everyone; the reader wants prose for the one
    card they opened.
    """
    _validate_coords(lat, lon)

    # The advisory names the place in its title and body, so the client should
    # pass `name` here for the same reason it does on the profile endpoint.
    place = LocationRef(
        latitude=lat, longitude=lon, name=name, country=country, country_code=country_code
    )
    profile = await assess_location(lat, lon, place=place)
    risk = next((r for r in profile.hazards if r.hazard == hazard), None)
    if risk is None:
        raise HTTPException(
            status_code=404,
            detail=(
                f"'{hazard.value}' is not a relevant hazard at this location. "
                f"Relevant here: {', '.join(r.hazard.value for r in profile.hazards) or 'none'}"
            ),
        )

    advisory = await generate_hazard_advisory(
        risk=risk, location=profile.location, role=role, language=language
    )
    offered = speech.offer(advisory, country_code)
    speech.prepare(offered)
    return {
        "advisory": advisory.model_dump(mode="json"),
        "risk": risk.model_dump(mode="json"),
        "sms_text": sms_text(advisory),
        # The languages offered at this place, so a client that has not loaded
        # the profile (the text-only pages) can offer the same choice.
        "languages": [lang.value for lang in profile.languages],
        # The advisory read aloud in the accent of this country, as a list of
        # clips; null when there is no tested voice for the language.
        "speech": offered,
    }


@router.get("/speech/{speech_id}/{number}.mp3")
@limiter.limit("120/minute")
async def speech_clip(
    request: Request,
    speech_id: str = Path(pattern="^[0-9a-f]{32}$"),
    number: int = Path(ge=0, le=99),
):
    """One line of an advisory, spoken. The ids come from the advisory's `speech`."""
    try:
        audio = await speech.clip(speech_id, number)
    except speech.SpeechUnavailable:
        raise HTTPException(status_code=503, detail="The voice is unavailable right now.")
    if audio is None:
        raise HTTPException(status_code=404, detail="No such clip")
    return Response(content=audio, media_type="audio/mpeg")


# ─── Higher ground ────────────────────────────────────────────────────────────


@router.get("/places/high-ground")
@limiter.limit("20/minute")
async def high_ground(
    request: Request,
    lat: float = Query(...),
    lon: float = Query(...),
    hazard: str = Query("flood", pattern="^(flood|tsunami)$"),
):
    """The nearest clearly higher ground, with walking directions (see high_ground.py)."""
    from app.hazards.high_ground import nearest_high_ground

    _validate_coords(lat, lon)
    try:
        return await nearest_high_ground(lat, lon, hazard)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"High-ground lookup failed at ({lat}, {lon}): {type(e).__name__}: {e}")
        raise HTTPException(status_code=502, detail="Terrain data is unavailable right now.")


# ─── Live global events ───────────────────────────────────────────────────────


@router.get("/hazards/events/live")
@limiter.limit("30/minute")
async def live_events(
    request: Request,
    min_magnitude: float = Query(4.5, ge=1.0, le=9.0),
    days: int = Query(7, ge=1, le=30),
):
    """
    Significant hazard events worldwide, for the map.

    The magnitude floor defaults to 4.5 because below roughly that the map
    becomes a continuous band tracing every plate boundary, which is a beautiful
    picture of plate tectonics and a useless early-warning display.
    """
    key = f"events:{min_magnitude}:{days}"
    try:
        result = await coalesce(key, lambda: global_events(min_magnitude=min_magnitude, days=days))
    except Exception:
        result = None
    # An empty earthquake list is how a failed USGS fetch looks (a week with no
    # M4.5+ anywhere on Earth does not happen), so it is treated as a failure.
    if result and result["earthquakes"]:
        if not result["unavailable"]:
            snapshots.save(key, "events", json.dumps(result), min_interval=300)
        return result
    stored = await snapshots.load(key)
    if stored:
        return _from_snapshot(*stored)
    if result is None:
        raise HTTPException(status_code=502, detail="Live event feeds are unavailable")
    return result


# ─── Places ───────────────────────────────────────────────────────────────────


@router.get("/places/search", response_model=list[PlaceResult])
@limiter.limit("40/minute")
async def search(
    request: Request,
    q: str = Query(..., min_length=2, max_length=120, description="Place name"),
    count: int = Query(8, ge=1, le=20),
):
    """Find a place by name, so a location can be chosen without GPS."""
    key = f"places:{' '.join(q.lower().split())}:{count}"
    places = await feeds.search_places(q, count=count)
    if places:
        snapshots.save(key, "places", json.dumps([p.model_dump(mode="json") for p in places]), min_interval=86400)
        return places
    # No results is also what a failed geocoder looks like; a stored answer for
    # the same query is the better reply in that case.
    stored = await snapshots.load(key)
    if stored:
        return _from_snapshot(*stored)
    return places
