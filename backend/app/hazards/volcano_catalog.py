"""
The volcanoes of the last 12,000 years (Smithsonian Holocene catalogue).

About 1,200 of them, so finding those near a place is a plain loop: it takes less than a
millisecond. `scripts/build_volcano_catalog.py` makes the file.
"""

import json
import logging
from dataclasses import dataclass, fields
from functools import lru_cache
from typing import Optional

from app.hazards.geo import haversine_km
from app.paths import DATA

logger = logging.getLogger(__name__)

CATALOG_FILE = DATA / "volcanoes.json"


@dataclass
class Volcano:
    """One row of the file, in the order of its columns."""

    number: int
    name: str
    country: Optional[str]
    region: Optional[str]
    type: Optional[str]
    last_eruption_year: Optional[int]
    elevation_m: Optional[int]
    latitude: float
    longitude: float

    @property
    def url(self) -> str:
        return f"https://volcano.si.edu/volcano.cfm?vn={self.number}"


@dataclass
class NearbyVolcano:
    volcano: Volcano
    distance_km: float


@lru_cache(maxsize=1)
def all_volcanoes() -> list[Volcano]:
    """
    Empty when the file cannot be read: that costs one hazard, not the whole API. In the same
    way, a row that is not complete costs one volcano.
    """
    columns = len(fields(Volcano))
    try:
        rows = json.loads(CATALOG_FILE.read_text())["volcanoes"]
        volcanoes = [Volcano(*row) for row in rows if len(row) == columns]
    except Exception as e:  # noqa: BLE001
        logger.error(f"Volcano catalog unavailable at {CATALOG_FILE}: {e}")
        return []
    logger.info(f"Loaded {len(volcanoes)} Holocene volcanoes from the Smithsonian catalog")
    return volcanoes


@lru_cache(maxsize=1)
def _by_number() -> dict[int, Volcano]:
    return {volcano.number: volcano for volcano in all_volcanoes()}


def by_number(number: int) -> Optional[Volcano]:
    """By Smithsonian number, which the eruption feed also uses."""
    return _by_number().get(number)


def nearby_volcanoes(
    latitude: float, longitude: float, radius_km: float = 150.0, limit: int = 5
) -> list[NearbyVolcano]:
    """The volcanoes within `radius_km`, nearest first."""
    found = [
        NearbyVolcano(volcano=v, distance_km=round(d, 1))
        for v in all_volcanoes()
        if (d := haversine_km(latitude, longitude, v.latitude, v.longitude)) <= radius_km
    ]
    found.sort(key=lambda nearby: nearby.distance_km)
    return found[:limit]
