"""Daily weather at a point: three months back and a week ahead (Open-Meteo)."""

from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Optional

from app.config import settings
from app.hazards.cache import TTLCache, geo_key
from app.hazards.feeds.client import get_json, try_json

FORECAST_API = settings.feed("weather")

# 92 days is the most Open-Meteo gives, and just the window that drought and dry fuel need.
PAST_DAYS = 92
FORECAST_DAYS = 7

# Our name for each daily figure, and Open-Meteo's.
_FIGURES = {
    "tmax": "temperature_2m_max",
    "tmin": "temperature_2m_min",
    "apparent_max": "apparent_temperature_max",
    "precip": "precipitation_sum",
    "wind_max": "wind_speed_10m_max",
    "gust_max": "wind_gusts_10m_max",
    "rh_min": "relative_humidity_2m_min",
}

_cache = TTLCache(ttl_seconds=3600)


@dataclass
class Weather:
    """
    One list per figure, a value for each of `dates`; the forecast starts at `forecast_start`.
    Gusts and humidity exist only in the forecast half.
    """

    dates: list[date]
    tmax: list[Optional[float]]
    tmin: list[Optional[float]]
    apparent_max: list[Optional[float]]
    precip: list[Optional[float]]
    wind_max: list[Optional[float]]
    gust_max: list[Optional[float]]
    rh_min: list[Optional[float]]
    forecast_start: int

    def past(self, values: list[Optional[float]], days: int) -> list[float]:
        """The last `days` observed values, without the gaps."""
        start = max(0, self.forecast_start - days)
        return [v for v in values[start:self.forecast_start] if v is not None]

    def future(self, values: list[Optional[float]]) -> list[float]:
        return [v for v in values[self.forecast_start:] if v is not None]


@dataclass
class DailyRain:
    date: date
    precipitation_sum: float


async def fetch_weather(latitude: float, longitude: float) -> Optional[Weather]:
    key = geo_key(latitude, longitude)
    cached = _cache.get(key)
    if cached is not None:
        return cached

    answer = await try_json(
        f"Weather at ({latitude}, {longitude})", FORECAST_API,
        {
            "latitude": latitude,
            "longitude": longitude,
            "daily": ",".join(_FIGURES.values()),
            "past_days": PAST_DAYS,
            "forecast_days": FORECAST_DAYS,
            "timezone": "UTC",
        },
    )
    daily = (answer or {}).get("daily") or {}
    dates = [date.fromisoformat(day) for day in daily.get("time") or []]
    if not dates:
        return None

    today = datetime.now(timezone.utc).date()
    weather = Weather(
        dates=dates,
        forecast_start=next((i for i, day in enumerate(dates) if day >= today), len(dates)),
        **{ours: daily.get(theirs) or [] for ours, theirs in _FIGURES.items()},
    )
    _cache.set(key, weather)
    return weather


async def fetch_rainfall(
    latitude: float, longitude: float, forecast_days: int, past_days: int,
) -> list[DailyRain]:
    """Daily rain in mm at a basin's upstream point. A gap counts as dry. Raises on failure."""
    answer = await get_json(
        FORECAST_API,
        {
            "latitude": latitude,
            "longitude": longitude,
            "daily": "precipitation_sum,rain_sum",
            "forecast_days": forecast_days,
            "past_days": past_days,
            "timeformat": "iso8601",
        },
        timeout=30.0,
    )
    daily = answer.get("daily", {})
    rain = daily.get("precipitation_sum", [])
    return [
        DailyRain(
            date=date.fromisoformat(day),
            precipitation_sum=rain[i] if i < len(rain) and rain[i] is not None else 0.0,
        )
        for i, day in enumerate(daily.get("time", []))
    ]
