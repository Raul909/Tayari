"""Distances, directions and points on a sphere."""

import math

EARTH_RADIUS_KM = 6371.0088

_COMPASS = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance along the Earth's surface between two points."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def destination_point(lat: float, lon: float, bearing_deg: float, distance_km: float) -> tuple[float, float]:
    """The point `distance_km` away along a compass bearing."""
    ang = distance_km / EARTH_RADIUS_KM
    brg = math.radians(bearing_deg)
    p1 = math.radians(lat)
    l1 = math.radians(lon)

    p2 = math.asin(math.sin(p1) * math.cos(ang) + math.cos(p1) * math.sin(ang) * math.cos(brg))
    l2 = l1 + math.atan2(
        math.sin(brg) * math.sin(ang) * math.cos(p1),
        math.cos(ang) - math.sin(p1) * math.sin(p2),
    )
    lat2 = math.degrees(p2)
    lon2 = (math.degrees(l2) + 540) % 360 - 180  # back into -180 to 180
    return round(lat2, 4), round(lon2, 4)


def ring_points(
    lat: float, lon: float, radii_km: tuple[float, ...], step_deg: int
) -> list[tuple[float, float, float]]:
    """(latitude, longitude, radius) every `step_deg` around each ring, nearest ring first."""
    return [
        (*destination_point(lat, lon, bearing, radius), radius)
        for radius in radii_km
        for bearing in range(0, 360, step_deg)
    ]


def compass_direction(lat1: float, lon1: float, lat2: float, lon2: float) -> str:
    """The way to walk from the first point to the second: "north-east"."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    bearing = (math.degrees(math.atan2(x, y)) + 360) % 360
    return _COMPASS[int((bearing + 22.5) // 45) % 8]
