"""
Volcanoes erupting now, and those that stopped recently (Smithsonian eruption catalogue).

This asks the Smithsonian's GeoServer and not volcano.si.edu, which answers every datacenter
with an HTML page meant to stop bots, under an HTTP 200. The GeoServer's records also carry
a `ContinuingEruption` flag, which is exactly the question.
"""

import logging
from dataclasses import dataclass
from datetime import date
from typing import Optional

from app.hazards.cache import TTLCache
from app.hazards.feeds.client import try_json

logger = logging.getLogger(__name__)

GVP_WFS = "https://webservices.volcano.si.edu/geoserver/GVP-VOTW/ows"
GVP_ERUPTIONS = {
    "service": "WFS",
    "version": "2.0.0",
    "request": "GetFeature",
    "typeName": "GVP-VOTW:E3WebApp_Eruptions1960",
    "outputFormat": "application/json",
}
LOOKBACK_YEARS = 3

_cache = TTLCache(ttl_seconds=6 * 3600, max_entries=4)


@dataclass
class Eruption:
    """One eruption. `continuing` is the Smithsonian's own finding that it has not ended."""

    volcano_number: int
    volcano_name: str
    latitude: float
    longitude: float
    vei: Optional[int]
    start: Optional[date]
    last_observed: Optional[date]
    continuing: bool

    @property
    def label(self) -> str:
        if self.continuing:
            if self.start:
                return f"erupting since {self.start.strftime('%B %Y')}"
            return "currently erupting"
        when = self.reference_date
        if when is None:
            return "recent eruption"
        return f"last active {when.strftime('%B %Y')}"

    @property
    def reference_date(self) -> Optional[date]:
        """The date recency is judged from: the last activity seen."""
        return self.last_observed or self.start


async def fetch_eruptions() -> Optional[list[Eruption]]:
    """
    Eruptions worldwide that continue or ended recently: a few hundred records, fetched once
    for everyone.

    None means "could not find out" and is never cached. A failure that looked like "nothing
    is erupting" once told Yogyakarta that Merapi was quiet while it erupted 30 km away.
    """
    cached = _cache.get("current")
    if cached is not None:
        return cached

    cutoff = date.today().year - LOOKBACK_YEARS
    answer = await try_json(
        "GVP eruption feed", GVP_WFS,
        {
            **GVP_ERUPTIONS,
            # By when activity was last seen, not when the eruption began: Merapi's began in
            # 2020 and continues.
            "cql_filter": (
                f"ContinuingEruption = true OR EndDateYear >= {cutoff} "
                f"OR StartDateYear >= {cutoff}"
            ),
            "count": 800,
        },
        timeout=40.0,
    )
    if answer is None:
        return None

    eruptions = [e for e in map(_parse, answer.get("features") or []) if e is not None]
    eruptions.sort(key=lambda e: (e.continuing, e.reference_date or date.min), reverse=True)
    _cache.set("current", eruptions)
    logger.info(
        f"GVP eruptions: {len(eruptions)} records "
        f"({sum(1 for e in eruptions if e.continuing)} continuing)"
    )
    return eruptions


def _parse(feature: dict) -> Optional[Eruption]:
    props = feature.get("properties") or {}
    number = props.get("VolcanoNumber")
    if not number:
        return None
    latitude, longitude = props.get("LatitudeDecimal"), props.get("LongitudeDecimal")
    if latitude is None or longitude is None:
        coordinates = (feature.get("geometry") or {}).get("coordinates") or []
        if len(coordinates) < 2:
            return None
        longitude, latitude = coordinates[0], coordinates[1]
    return Eruption(
        volcano_number=int(number),
        volcano_name=props.get("VolcanoName") or "Unknown volcano",
        latitude=float(latitude),
        longitude=float(longitude),
        vei=props.get("ExplosivityIndexMax"),
        start=_date(props, "StartDate"),
        last_observed=_date(props, "EndDate"),
        continuing=_is_true(props.get("ContinuingEruption")),
    )


def _date(props: dict, prefix: str) -> Optional[date]:
    year = props.get(f"{prefix}Year")
    if not year:
        return None
    try:
        return date(
            int(year),
            int(props.get(f"{prefix}Month") or 1) or 1,
            int(props.get(f"{prefix}Day") or 1) or 1,
        )
    except (ValueError, TypeError):
        return None


def _is_true(value) -> bool:
    # GeoServer sends the words 'True' and 'False', and bool("False") is True: a plain cast
    # would call every eruption of the last three years a current one.
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "t"}
