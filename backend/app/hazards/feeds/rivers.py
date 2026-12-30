"""River flow at a point: past, forecast and what is usual (Copernicus GloFAS, through Open-Meteo)."""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

from app.config import settings
from app.hazards.cache import TTLCache, geo_key
from app.hazards.feeds.client import get_json, try_json
from app.hazards.feeds.stats import percentile
from app.models.schemas import DailyDischarge

RIVER_API = settings.feed("flood")

# The daily figures GloFAS publishes, and the field each one fills.
_FIGURES = ("discharge_mean", "discharge_max", "discharge_min", "discharge_median")

RECORD_YEARS = 5

_record_cache = TTLCache(ttl_seconds=7 * 24 * 3600, max_entries=256)


@dataclass
class RiverRecord:
    """What is usual for a river, from its own recent years."""

    years: int
    p50: float
    p98: float
    median_annual_max: Optional[float] = None

    @property
    def bankfull(self) -> float:
        """
        The flow that fills the channel, in m³/s: the median yearly peak, which returns about
        every two years. Not the 98th percentile of daily flow, which a river passes on seven
        days of every year; that is a wet season, not a flood.
        """
        if self.median_annual_max is not None:
            return self.median_annual_max
        return self.p98

    @property
    def has_river(self) -> bool:
        """
        Whether GloFAS models a river here. Off the network it still returns a number, only a
        tiny one, and a hilltop in the desert would "flood" the first time it rained.
        """
        return self.p98 >= 1.0


async def fetch_river_discharge(
    latitude: float, longitude: float, forecast_days: int = 7, past_days: int = 30,
) -> list[DailyDischarge]:
    """Daily flow from `past_days` ago (at most 92) to `forecast_days` ahead. Raises on failure."""
    return await _fetch_daily(
        latitude, longitude, {"forecast_days": forecast_days, "past_days": past_days}
    )


async def fetch_historical_discharge(
    latitude: float, longitude: float, start_date: str, end_date: str,
) -> list[DailyDischarge]:
    """Daily flow between two dates (YYYY-MM-DD). Raises on failure."""
    return await _fetch_daily(latitude, longitude, {"start_date": start_date, "end_date": end_date})


async def _fetch_daily(latitude: float, longitude: float, period: dict) -> list[DailyDischarge]:
    answer = await get_json(
        RIVER_API,
        {
            "latitude": latitude,
            "longitude": longitude,
            "daily": ",".join(["river_discharge", *(f"river_{name}" for name in _FIGURES)]),
            **period,
            "timeformat": "iso8601",
        },
        timeout=30.0,
    )
    daily = answer.get("daily", {})

    def value(name: str, day: int) -> Optional[float]:
        values = daily.get(f"river_{name}", [])
        return values[day] if day < len(values) else None

    return [
        DailyDischarge(date=date.fromisoformat(day), **{name: value(name, i) for name in _FIGURES})
        for i, day in enumerate(daily.get("time", []))
    ]


async def fetch_river_record(latitude: float, longitude: float) -> Optional[RiverRecord]:
    """
    Five years of daily flow, reduced to what is usual here.

    The eight basins have thresholds set from real floods. Anywhere else has none, and no
    single number fits rivers from a stream to the Amazon, so the river's own record has to
    say what is high for it.
    """
    key = geo_key(latitude, longitude, precision=2)
    cached = _record_cache.get(key)
    if cached is not None:
        return cached

    end = date.today() - timedelta(days=2)
    answer = await try_json(
        f"River record at ({latitude}, {longitude})", RIVER_API,
        {
            "latitude": latitude,
            "longitude": longitude,
            "daily": "river_discharge",
            "start_date": (end - timedelta(days=365 * RECORD_YEARS)).isoformat(),
            "end_date": end.isoformat(),
        },
        timeout=45.0,
    )
    daily = (answer or {}).get("daily") or {}
    flows = [
        (day, flow)
        for day, flow in zip(daily.get("time") or [], daily.get("river_discharge") or [])
        if flow is not None
    ]
    if len(flows) < 365:
        return None

    values = [flow for _, flow in flows]
    peaks: dict[str, float] = {}
    for day, flow in flows:
        year = day[:4]
        peaks[year] = max(flow, peaks.get(year, flow))

    record = RiverRecord(
        years=RECORD_YEARS,
        p50=percentile(values, 0.50) or 0.0,
        p98=percentile(values, 0.98) or 0.0,
        median_annual_max=percentile(list(peaks.values()), 0.50) if len(peaks) >= 3 else None,
    )
    _record_cache.set(key, record)
    return record
