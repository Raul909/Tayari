"""Earthquakes: near a place, around the world, and over the past century (USGS)."""

import asyncio
import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Optional

import httpx

from app.hazards.cache import TTLCache, geo_key
from app.hazards.feeds.client import get_json, try_json
from app.hazards.geo import haversine_km
from app.models.hazards import HazardEvent, HazardType

logger = logging.getLogger(__name__)

USGS_COUNT = "https://earthquake.usgs.gov/fdsnws/event/1/count"
USGS_QUERY = "https://earthquake.usgs.gov/fdsnws/event/1/query"
USGS_EVENT_PAGE = "https://earthquake.usgs.gov/earthquakes/eventpage/"
USGS_MONTH_FEED = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_month.geojson"

RECENT_RADIUS_KM = 400
RECENT_DAYS = 30
RECENT_MIN_MAGNITUDE = 2.5
RECENT_LIMIT = 25

HISTORY_RADIUS_KM = 250
HISTORY_SINCE_YEAR = 1970
# Tsunami cross oceans. 3,000 km reaches the faults that threaten a coast (Sumatra from Sri
# Lanka, Chile from Polynesia), and about M7.5 is the least that sends a dangerous wave that far.
OCEAN_RADIUS_KM = 3000
OCEAN_MIN_MAGNITUDE = 7.5

_history_cache = TTLCache(ttl_seconds=24 * 3600, max_entries=256)
_recent_cache = TTLCache(ttl_seconds=180)
_month_lock = asyncio.Lock()


@dataclass
class SeismicHistory:
    """How often, and how hard, the ground near a place has shaken."""

    radius_km: int
    since_year: int
    count_m45: int
    max_magnitude: Optional[float] = None
    max_event_year: Optional[int] = None
    max_event_place: Optional[str] = None
    # Great earthquakes across the surrounding ocean, apart from the local count: the 2004
    # tsunami killed people in Chennai from 1,500 km away, where the ground hardly ever shakes.
    distant_great_quakes: int = 0
    distant_radius_km: int = 0

    @property
    def annual_rate_m45(self) -> float:
        return self.count_m45 / max(1, date.today().year - self.since_year)


async def fetch_seismic_history(latitude: float, longitude: float) -> Optional[SeismicHistory]:
    """
    Nobody can say when the next earthquake comes, but "107 of magnitude 4.5 or more within
    250 km since 1970" is true, and tells people something about the building they live in.
    """
    key = geo_key(latitude, longitude, precision=1)
    cached = _history_cache.get(key)
    if cached is not None:
        return cached

    here = {"format": "geojson", "latitude": latitude, "longitude": longitude}
    try:
        local, largest, distant = await asyncio.gather(
            get_json(USGS_COUNT, {
                **here, "maxradiuskm": HISTORY_RADIUS_KM, "minmagnitude": 4.5,
                "starttime": f"{HISTORY_SINCE_YEAR}-01-01",
            }),
            get_json(USGS_QUERY, {
                **here, "maxradiuskm": 300, "minmagnitude": 5.0, "starttime": "1900-01-01",
                "orderby": "magnitude", "limit": 1,
            }),
            get_json(USGS_COUNT, {
                **here, "maxradiuskm": OCEAN_RADIUS_KM, "minmagnitude": OCEAN_MIN_MAGNITUDE,
                "starttime": "1900-01-01",
            }),
        )
        history = SeismicHistory(
            radius_km=HISTORY_RADIUS_KM,
            since_year=HISTORY_SINCE_YEAR,
            count_m45=local.get("count") or 0,
            distant_great_quakes=distant.get("count") or 0,
            distant_radius_km=OCEAN_RADIUS_KM,
        )
        for quake in (largest.get("features") or [])[:1]:
            props = quake.get("properties") or {}
            when = _utc(props.get("time"))
            history.max_magnitude = props.get("mag")
            history.max_event_place = props.get("place")
            history.max_event_year = when.year if when else None
    except Exception as e:  # noqa: BLE001
        logger.warning(f"USGS seismic history failed at ({latitude}, {longitude}): {e}")
        return None

    _history_cache.set(key, history)
    return history


async def fetch_month_catalog() -> Optional[list[dict]]:
    """
    Every earthquake of M2.5 or more on Earth in the past 30 days: one small file that serves
    every place, where asking USGS about each place takes about eight seconds.
    """
    # The lock stops a burst of first visitors from each downloading it.
    async with _month_lock:
        cached = _recent_cache.get("month-catalog")
        if cached is not None:
            return cached
        answer = await try_json(
            "USGS month feed", USGS_MONTH_FEED, {}, timeout=httpx.Timeout(8.0, connect=5.0)
        )
        if answer is None:
            return None
        quakes = answer.get("features") or []
        _recent_cache.set("month-catalog", quakes)
        return quakes


async def fetch_recent_quakes(latitude: float, longitude: float) -> Optional[list[HazardEvent]]:
    """Earthquakes near this point in the last 30 days, largest first."""
    key = geo_key(latitude, longitude)
    cached = _recent_cache.get(key)
    if cached is not None:
        return cached

    catalog = await fetch_month_catalog()
    if catalog is not None:
        quakes = [
            quake for quake in _events(catalog, latitude, longitude)
            if quake.distance_km <= RECENT_RADIUS_KM and (quake.magnitude or 0) >= RECENT_MIN_MAGNITUDE
        ]
        quakes.sort(key=lambda quake: quake.magnitude or 0, reverse=True)
        quakes = quakes[:RECENT_LIMIT]
    else:
        # The shared file is down: ask about this point alone.
        answer = await try_json(
            f"USGS recent quakes at ({latitude}, {longitude})", USGS_QUERY,
            {
                "format": "geojson",
                "latitude": latitude,
                "longitude": longitude,
                "maxradiuskm": RECENT_RADIUS_KM,
                "minmagnitude": RECENT_MIN_MAGNITUDE,
                "starttime": _days_ago(RECENT_DAYS),
                "orderby": "magnitude",
                "limit": RECENT_LIMIT,
            },
        )
        if answer is None:
            return None
        quakes = _events(answer.get("features") or [], latitude, longitude)

    _recent_cache.set(key, quakes)
    return quakes


async def fetch_global_quakes(min_magnitude: float = 4.5, days: int = 7) -> list[HazardEvent]:
    """Earthquakes worldwide, newest first, for the map. Empty when the feed fails."""
    key = f"global|{min_magnitude}|{days}"
    cached = _recent_cache.get(key)
    if cached is not None:
        return cached

    answer = await try_json(
        "USGS global quake feed", USGS_QUERY,
        {
            "format": "geojson",
            "minmagnitude": min_magnitude,
            "starttime": _days_ago(days),
            "orderby": "time",
            "limit": 200,
        },
    )
    if answer is None:
        return []
    quakes = _events(answer.get("features") or [], 0.0, 0.0)
    for quake in quakes:
        quake.distance_km = None  # there is no place to measure from
    _recent_cache.set(key, quakes)
    return quakes


def _days_ago(days: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).date().isoformat()


def _utc(epoch_ms: Optional[float]) -> Optional[datetime]:
    return datetime.fromtimestamp(epoch_ms / 1000, tz=timezone.utc) if epoch_ms else None


def _events(features: list[dict], latitude: float, longitude: float) -> list[HazardEvent]:
    """USGS records as events, with their distance from a point."""
    events = []
    for feature in features:
        props = feature.get("properties") or {}
        coordinates = (feature.get("geometry") or {}).get("coordinates") or []
        if len(coordinates) < 2:
            continue
        lon, lat, *rest = coordinates
        depth = rest[0] if rest else None
        event_id = feature.get("id") or props.get("code") or f"{lat},{lon}"
        events.append(HazardEvent(
            id=str(event_id),
            hazard=HazardType.EARTHQUAKE,
            title=props.get("title") or props.get("place") or "Earthquake",
            latitude=lat,
            longitude=lon,
            occurred_at=_utc(props.get("time")),
            magnitude=props.get("mag"),
            depth_km=round(depth, 1) if isinstance(depth, (int, float)) else None,
            distance_km=round(haversine_km(latitude, longitude, lat, lon), 1),
            url=props.get("url") or f"{USGS_EVENT_PAGE}{event_id}",
            detail=props.get("place"),
        ))
    return events
