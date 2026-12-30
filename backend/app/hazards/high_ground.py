"""
The nearest clearly higher ground, for floods and tsunami.

"Move to higher ground" is the first line of that advice, and leaves out which way and how
far. This looks at the elevation model on rings out to 5 km and returns the nearest point
that is clearly higher, with walking directions. It knows heights and not roads, rivers or
fences, and the answer says so.
"""

from app.hazards.cache import TTLCache
from app.hazards.feeds.elevation import fetch_elevations
from app.hazards.geo import compass_direction, haversine_km, ring_points

RADII_KM = (0.3, 0.6, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0)
STEP_DEG = 30  # 12 directions x 8 rings + here = 97 points, under the 100 of one request

_cache = TTLCache(ttl_seconds=7 * 24 * 3600, max_entries=2048)


async def nearest_high_ground(latitude: float, longitude: float, hazard: str = "flood") -> dict:
    """Raises when the elevation model does not answer."""
    key = f"{latitude:.3f},{longitude:.3f}|{hazard}"
    cached = _cache.get(key)
    if cached is not None:
        return cached

    around = ring_points(latitude, longitude, RADII_KM, STEP_DEG)
    elevations = await fetch_elevations(
        [(latitude, longitude)] + [(lat, lon) for lat, lon, _ in around]
    )
    if len(elevations) != len(around) + 1 or elevations[0] is None:
        raise RuntimeError("elevation model returned an incomplete sample")

    here = float(elevations[0])
    needed = _safe_height(hazard, here)
    result: dict = {
        "hazard": hazard,
        "elevation_m": round(here),
        "needed_m": round(needed),
        "target": None,
        "note": (
            "Based on terrain data, not on roads or paths. Check the way is passable, "
            "and follow official evacuation routes where they exist."
        ),
    }
    high_enough = [
        (radius, -elevation, lat, lon)
        for (lat, lon, radius), elevation in zip(around, elevations[1:])
        if elevation is not None and elevation > 0 and elevation >= needed
    ]
    if here >= needed:
        result["already_high"] = True
    elif high_enough:
        # The nearest, and among equally near points the highest, then the first one looked at.
        _, depth, lat, lon = min(high_enough, key=lambda point: point[:2])
        result["target"] = {
            "latitude": lat,
            "longitude": lon,
            "elevation_m": round(-depth),
            "gain_m": round(-depth - here),
            "distance_km": round(haversine_km(latitude, longitude, lat, lon), 1),
            "direction": compass_direction(latitude, longitude, lat, lon),
            "directions_url": (
                "https://www.google.com/maps/dir/?api=1"
                f"&origin={latitude},{longitude}&destination={lat},{lon}&travelmode=walking"
            ),
            "osm_url": (
                "https://www.openstreetmap.org/directions?engine=fossgis_osrm_foot"
                f"&route={latitude}%2C{longitude}%3B{lat}%2C{lon}"
            ),
        }
    else:
        result["note"] = (
            "No clearly higher ground within 5 km. Follow official evacuation routes, "
            "or move to an upper floor of a strong, multi-storey building."
        )

    _cache.set(key, result)
    return result


def _safe_height(hazard: str, here: float) -> float:
    """The height a safe spot must reach, in metres above the sea."""
    if hazard == "tsunami":
        # Tsunami guidance is measured from the sea: at least 30 m.
        return 30.0
    # A flood is measured from the ground that floods.
    return here + 15.0
