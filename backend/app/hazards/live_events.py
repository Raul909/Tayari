"""What is happening on Earth now, for the world map: recent earthquakes and erupting volcanoes."""

from datetime import datetime, timezone

from app.hazards import volcano_catalog
from app.hazards.feeds.earthquakes import fetch_global_quakes
from app.hazards.feeds.eruptions import Eruption, fetch_eruptions
from app.models.hazards import HazardType


async def global_events(min_magnitude: float = 4.5, days: int = 7) -> dict:
    """Below about M4.5 the map becomes a solid band along every plate boundary."""
    quakes = await fetch_global_quakes(min_magnitude=min_magnitude, days=days)
    eruptions = await fetch_eruptions()
    return {
        "earthquakes": [quake.model_dump(mode="json") for quake in quakes],
        "volcanoes": [_volcano_marker(e) for e in eruptions or [] if e.continuing],
        # "Could not find out" must not look like a world where nothing erupts.
        "unavailable": [] if eruptions is not None else ["volcanoes"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sources": [
            "USGS Earthquake Hazards Program",
            "Smithsonian Global Volcanism Program — eruption catalog",
        ],
    }


def _volcano_marker(eruption: Eruption) -> dict:
    volcano = volcano_catalog.by_number(eruption.volcano_number)
    return {
        "id": f"gvp-{eruption.volcano_number}",
        "hazard": HazardType.VOLCANO.value,
        "title": f"{eruption.volcano_name} — {eruption.label}",
        "name": eruption.volcano_name,
        "country": volcano.country if volcano else None,
        "latitude": eruption.latitude,
        "longitude": eruption.longitude,
        "status": eruption.label,
        "vei": eruption.vei,
        "url": volcano.url if volcano else "https://volcano.si.edu/",
    }
