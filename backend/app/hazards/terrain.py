"""
The shape of the ground around a place: how high, how steep, how far from the sea.

Landslides, tsunami and storm surge all depend on it. A coastline map or a world map of slopes
would be hundreds of megabytes, so this reads one elevation model at 37 points instead. A
point at sea level is sea, so the nearest one gives the distance to the coast, and the
differences in height give the slope.
"""

import logging
import math

from app.hazards.cache import TTLCache, geo_key
from app.hazards.feeds.elevation import fetch_elevations
from app.hazards.geo import ring_points
from app.models.hazards import TerrainProfile

logger = logging.getLogger(__name__)

# The inner rings show slopes, the outer ones look for the sea. Past 200 km it no longer
# matters for tsunami.
RADII_KM = (3.0, 8.0, 20.0, 50.0, 120.0, 200.0)
STEP_DEG = 60
# Slope and relief use only the ground this near: a plain is not steep because there are
# mountains 150 km away.
NEARBY_KM = 20.0
COASTAL_KM = 50.0

# A month: the ground does not move.
_cache = TTLCache(ttl_seconds=30 * 24 * 3600, max_entries=512)


async def fetch_terrain(latitude: float, longitude: float) -> TerrainProfile:
    """The ground around a point. Empty when the elevation model cannot be read."""
    key = geo_key(latitude, longitude, precision=2)
    cached = _cache.get(key)
    if cached is not None:
        return cached

    around = ring_points(latitude, longitude, RADII_KM, STEP_DEG)
    try:
        elevations = await fetch_elevations(
            [(latitude, longitude)] + [(lat, lon) for lat, lon, _ in around]
        )
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Terrain probe failed at ({latitude}, {longitude}): {e}")
        return TerrainProfile()
    if len(elevations) != len(around) + 1:
        logger.warning(f"Terrain probe returned {len(elevations)} elevations for {len(around) + 1} points")
        if not elevations:
            return TerrainProfile()

    here = elevations[0]
    samples = [
        (radius, elevation)
        for (_, _, radius), elevation in zip(around, elevations[1:])
        if elevation is not None
    ]
    terrain = _describe(here, samples)
    if here is not None:  # an empty answer kept for a month would make one bad minute last
        _cache.set(key, terrain)
    return terrain


def _describe(here: float | None, samples: list[tuple[float, float]]) -> TerrainProfile:
    """The profile, from the height here and (distance in km, height) around it."""
    # The model gives 0 over water. Land at exactly 0 m is rare, and calling it coastal errs
    # on the safe side.
    sea = [radius for radius, elevation in samples if elevation <= 0.0]
    coast_km = min(sea) if sea else None

    nearby = [(radius, elevation) for radius, elevation in samples if elevation > 0 and radius <= NEARBY_KM]
    steepest = (
        max((_slope_deg(abs(elevation - here), radius) for radius, elevation in nearby), default=0.0)
        if here is not None else 0.0
    )
    heights = [elevation for _, elevation in nearby]
    if here is not None and here > 0:
        heights.append(here)

    return TerrainProfile(
        elevation_m=here,
        distance_to_coast_km=coast_km,
        local_relief_m=round(max(heights) - min(heights), 1) if len(heights) >= 2 else None,
        max_slope_deg=round(steepest, 2) if steepest else None,
        is_coastal=coast_km is not None and coast_km <= COASTAL_KM,
    )


def _slope_deg(rise_m: float, run_km: float) -> float:
    return math.degrees(math.atan((rise_m / 1000.0) / run_km))
