"""
The nearest clearly higher ground, for floods and tsunami.

"Move to higher ground" is the first line of every flood and tsunami advisory,
and on its own it is not much help: which way, and how far? This samples the
same elevation model the terrain probe uses, on rings out to 5 km, and returns
the nearest point that is clearly higher, with walking directions.

It is terrain, not a route: the model does not know about rivers in the way,
fences or flooded roads. The answer says so, and points to official evacuation
routes where they exist.
"""

import logging
import math
from typing import Optional

from app.hazards import feeds
from app.hazards.cache import TTLCache
from app.hazards.geo import ELEVATION_API, destination_point, haversine_km

logger = logging.getLogger(__name__)

RADII_KM = (0.3, 0.6, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0)
BEARINGS = tuple(range(0, 360, 30))  # 12 directions x 8 rings + centre = 97 (< 100 per call)

# Ground does not move; a week keeps repeat lookups free.
_cache = TTLCache(ttl_seconds=7 * 24 * 3600, max_entries=2048)

_COMPASS = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"]


def _compass(bearing: float) -> str:
    return _COMPASS[int(((bearing % 360) + 22.5) // 45) % 8]


def _bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def _needed(hazard: str, here: float) -> float:
    """The elevation a safe spot must reach."""
    if hazard == "tsunami":
        # Tsunami guidance is absolute: get to at least 30 m above sea level.
        # A place already above that is safe from the wave where it stands.
        return 30.0
    # Floods are relative: clearly above the ground that floods here.
    return here + 15.0


async def nearest_high_ground(latitude: float, longitude: float, hazard: str = "flood") -> dict:
    key = f"{latitude:.3f},{longitude:.3f}|{hazard}"
    cached = _cache.get(key)
    if cached is not None:
        return cached

    points = [(latitude, longitude, 0.0)]
    for radius in RADII_KM:
        for bearing in BEARINGS:
            plat, plon = destination_point(latitude, longitude, bearing, radius)
            points.append((plat, plon, radius))

    client = await feeds.get_client()
    resp = await client.get(
        ELEVATION_API,
        params={
            "latitude": ",".join(str(p[0]) for p in points),
            "longitude": ",".join(str(p[1]) for p in points),
        },
        timeout=20.0,
    )
    resp.raise_for_status()
    elevations = resp.json().get("elevation") or []
    if len(elevations) != len(points) or elevations[0] is None:
        raise RuntimeError("elevation model returned an incomplete sample")

    here = float(elevations[0])
    target_elev = _needed(hazard, here)
    result: dict = {
        "hazard": hazard,
        "elevation_m": round(here),
        "needed_m": round(target_elev),
        "target": None,
        "note": (
            "Based on terrain data, not on roads or paths. Check the way is passable, "
            "and follow official evacuation routes where they exist."
        ),
    }

    if here >= target_elev:
        result["already_high"] = True
    else:
        best: Optional[tuple] = None
        for (plat, plon, radius), elev in zip(points[1:], elevations[1:]):
            if elev is None or elev <= 0 or elev < target_elev:
                continue
            distance = haversine_km(latitude, longitude, plat, plon)
            # Nearest first; among equally near points, the higher one.
            rank = (radius, -elev)
            if best is None or rank < best[0]:
                best = (rank, plat, plon, elev, distance)
        if best is not None:
            _, plat, plon, elev, distance = best
            bearing = _bearing(latitude, longitude, plat, plon)
            result["target"] = {
                "latitude": plat,
                "longitude": plon,
                "elevation_m": round(elev),
                "gain_m": round(elev - here),
                "distance_km": round(distance, 1),
                "direction": _compass(bearing),
                "directions_url": (
                    "https://www.google.com/maps/dir/?api=1"
                    f"&origin={latitude},{longitude}&destination={plat},{plon}&travelmode=walking"
                ),
                "osm_url": (
                    "https://www.openstreetmap.org/directions?engine=fossgis_osrm_foot"
                    f"&route={latitude}%2C{longitude}%3B{plat}%2C{plon}"
                ),
            }
        else:
            result["note"] = (
                "No clearly higher ground within 5 km. Follow official evacuation routes, "
                "or move to an upper floor of a strong, multi-storey building."
            )

    _cache.set(key, result)
    return result
