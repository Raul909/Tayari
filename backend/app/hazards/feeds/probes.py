"""
Whether each upstream answers, for /health/feeds.

A failed fetch and a quiet week can look the same further on. This says which of Tayari's own
senses have gone dark.
"""

import asyncio
import time

import httpx

from app.hazards.feeds.climate import ARCHIVE_API
from app.hazards.feeds.earthquakes import USGS_COUNT
from app.hazards.feeds.elevation import ELEVATION_API
from app.hazards.feeds.eruptions import GVP_ERUPTIONS, GVP_WFS
from app.hazards.feeds.places import GEOCODE_API
from app.hazards.feeds.rivers import RIVER_API
from app.hazards.feeds.weather import FORECAST_API

# The smallest request each one accepts.
_PROBES = {
    "weather (Open-Meteo forecast)": (
        FORECAST_API,
        {"latitude": 0, "longitude": 0, "daily": "temperature_2m_max", "forecast_days": 1},
    ),
    "archive (Open-Meteo reanalysis)": (
        ARCHIVE_API,
        {
            "latitude": 0, "longitude": 0,
            "start_date": "2025-01-01", "end_date": "2025-01-02", "daily": "precipitation_sum",
        },
    ),
    "elevation (Copernicus DEM)": (ELEVATION_API, {"latitude": 0, "longitude": 0}),
    "discharge (GloFAS)": (
        RIVER_API,
        {"latitude": 25.6, "longitude": 85.1, "daily": "river_discharge", "forecast_days": 1},
    ),
    "geocoding (Open-Meteo)": (GEOCODE_API, {"name": "Nairobi", "count": 1, "format": "json"}),
    "earthquakes (USGS)": (
        USGS_COUNT, {"format": "geojson", "minmagnitude": 6, "starttime": "2026-01-01"},
    ),
    "volcanoes (Smithsonian GVP)": (
        GVP_WFS, {**GVP_ERUPTIONS, "cql_filter": "ContinuingEruption = true", "count": 1},
    ),
}


async def probe_feeds() -> list[dict]:
    """One request to each upstream, all at once."""
    return await asyncio.gather(*(_probe(name, *request) for name, request in _PROBES.items()))


async def _probe(name: str, url: str, params: dict) -> dict:
    started = time.monotonic()

    def elapsed_ms() -> int:
        return round((time.monotonic() - started) * 1000)

    try:
        # Its own client, so a probe never borrows a connection that already works.
        async with httpx.AsyncClient(timeout=25.0, follow_redirects=True) as client:
            response = await client.get(url, params=params)
        return {
            "feed": name,
            "ok": response.status_code == 200,
            "status": response.status_code,
            "ms": elapsed_ms(),
            "bytes": len(response.content),
            "content_type": response.headers.get("content-type", "")[:40],
        }
    except Exception as e:  # noqa: BLE001
        return {
            "feed": name,
            "ok": False,
            "ms": elapsed_ms(),
            "error": f"{type(e).__name__}: {str(e)[:160]}",
        }
