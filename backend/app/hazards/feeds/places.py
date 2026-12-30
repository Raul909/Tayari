"""Finding a place by its name (Open-Meteo's geocoder)."""

from app.config import settings
from app.hazards.cache import TTLCache
from app.hazards.feeds.client import try_json
from app.models.hazards import PlaceResult

GEOCODE_API = settings.feed("geocode")

_cache = TTLCache(ttl_seconds=24 * 3600)


async def search_places(name: str, count: int = 8) -> list[PlaceResult]:
    """The places called `name`, best match first. Empty when none is found or the search fails."""
    query = name.strip()
    if len(query) < 2:
        return []
    key = f"{query.lower()}|{count}"
    cached = _cache.get(key)
    if cached is not None:
        return cached

    answer = await try_json(
        f"Geocoding '{query}'", GEOCODE_API,
        {"name": query, "count": count, "language": "en", "format": "json"},
    )
    if answer is None:
        return []

    places = [
        PlaceResult(
            name=r.get("name") or query,
            latitude=r["latitude"],
            longitude=r["longitude"],
            country=r.get("country"),
            country_code=r.get("country_code"),
            admin1=r.get("admin1"),
            population=r.get("population"),
            timezone=r.get("timezone"),
        )
        for r in answer.get("results") or []
        if r.get("latitude") is not None and r.get("longitude") is not None
    ]
    _cache.set(key, places)
    return places
