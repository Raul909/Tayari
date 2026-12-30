"""
Everything known about one place at one moment, gathered once and read by every assessor.

Nine hazards ask different questions of the same few observations: the rain that drives a
flood also drives a landslide and, when it is missing, a drought.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Optional

from app.hazards.cache import coalesce
from app.hazards.feeds.climate import Climate, fetch_climate
from app.hazards.feeds.earthquakes import SeismicHistory, fetch_recent_quakes, fetch_seismic_history
from app.hazards.feeds.eruptions import Eruption, fetch_eruptions
from app.hazards.feeds.rivers import RiverRecord, fetch_river_discharge, fetch_river_record
from app.hazards.feeds.weather import Weather, fetch_weather
from app.hazards.terrain import fetch_terrain
from app.hazards.volcano_catalog import NearbyVolcano, nearby_volcanoes
from app.models.hazards import HazardEvent, TerrainProfile
from app.models.schemas import DailyDischarge

logger = logging.getLogger(__name__)


@dataclass
class HazardContext:
    """What the feeds said. A feed that failed left None (or nothing), and its name in `failed_feeds`."""

    latitude: float
    longitude: float

    terrain: TerrainProfile = field(default_factory=TerrainProfile)
    weather: Optional[Weather] = None
    climate: Optional[Climate] = None
    discharge: Optional[list[DailyDischarge]] = None
    river_record: Optional[RiverRecord] = None
    seismic: Optional[SeismicHistory] = None
    recent_quakes: Optional[list[HazardEvent]] = None
    volcanoes: list[NearbyVolcano] = field(default_factory=list)
    eruptions: list[Eruption] = field(default_factory=list)

    failed_feeds: list[str] = field(default_factory=list)

    @property
    def partial(self) -> bool:
        return bool(self.failed_feeds)


async def build_context(latitude: float, longitude: float) -> HazardContext:
    """
    Ask every feed about a place, once at a time for each place: a reader who opens a card
    asks for the advice while the profile may still be gathering, and the two share one set
    of requests.
    """
    return await coalesce(
        f"context:{latitude:.4f},{longitude:.4f}",
        lambda: _gather(latitude, longitude),
    )


async def _gather(latitude: float, longitude: float) -> HazardContext:
    feeds = {
        "terrain": fetch_terrain(latitude, longitude),
        "weather": fetch_weather(latitude, longitude),
        "climate": fetch_climate(latitude, longitude),
        # All the history there is, since a place outside the basins has no set thresholds.
        "discharge": fetch_river_discharge(latitude, longitude, forecast_days=7, past_days=92),
        "river_record": fetch_river_record(latitude, longitude),
        "seismic": fetch_seismic_history(latitude, longitude),
        "earthquakes": fetch_recent_quakes(latitude, longitude),
        "eruptions": fetch_eruptions(),
    }
    # One feed raising must not cancel the others.
    results = await asyncio.gather(*feeds.values(), return_exceptions=True)

    found, failed = {}, []
    for name, result in zip(feeds, results):
        if isinstance(result, BaseException):
            logger.warning(f"Feed '{name}' raised: {result}")
            result = None
        if result is None:
            failed.append(name)
        found[name] = result
    if failed:
        logger.info(f"Context for ({latitude}, {longitude}) is partial; failed: {failed}")

    return HazardContext(
        latitude=latitude,
        longitude=longitude,
        terrain=found["terrain"] or TerrainProfile(),
        weather=found["weather"],
        climate=found["climate"],
        discharge=found["discharge"],
        river_record=found["river_record"],
        seismic=found["seismic"],
        recent_quakes=found["earthquakes"],
        volcanoes=nearby_volcanoes(latitude, longitude),
        eruptions=found["eruptions"] or [],
        failed_feeds=failed,
    )
