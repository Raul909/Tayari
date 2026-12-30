"""How high the ground is (the Copernicus elevation model, through Open-Meteo)."""

from typing import Optional

from app.config import settings
from app.hazards.feeds.client import get_json

ELEVATION_API = settings.feed("elevation")


async def fetch_elevations(points: list[tuple[float, float]]) -> list[Optional[float]]:
    """
    Metres above sea level at each (latitude, longitude), in one request of at most 100
    points. The sea is 0. Raises on failure: what a missing elevation means is the caller's
    to decide.
    """
    answer = await get_json(
        ELEVATION_API,
        {
            "latitude": ",".join(str(latitude) for latitude, _ in points),
            "longitude": ",".join(str(longitude) for _, longitude in points),
        },
        timeout=20.0,
    )
    return answer.get("elevation") or []
