"""
What is normal at a place, from five years of past weather (Open-Meteo's reanalysis archive).

No fixed threshold works across a planet: 38 °C is an ordinary afternoon in Khartoum and a
deadly one in Glasgow. Heat, wildfire and drought are all judged against these local figures.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional

from app.config import settings
from app.hazards.cache import TTLCache, geo_key
from app.hazards.feeds.client import try_json
from app.hazards.feeds.stats import mean, percentile

ARCHIVE_API = settings.feed("archive")

YEARS = 5
SEASON_DAYS = 15  # each side of today's date

_cache = TTLCache(ttl_seconds=7 * 24 * 3600, max_entries=256)


@dataclass
class Climate:
    years: int
    # The hottest hour of the day at this time of year, so a July heatwave is compared with
    # July and not with the whole year.
    tmax_seasonal_mean: Optional[float] = None
    tmax_seasonal_p90: Optional[float] = None
    tmax_seasonal_p98: Optional[float] = None
    # The rain that fell in the 90 days before today's date, in each past year.
    precip_90d_history: list[float] = field(default_factory=list)
    annual_precip_mean: Optional[float] = None
    # How unevenly rain falls: the wettest month less the driest, over the average month.
    # Amsterdam and a Mediterranean hillside can get the same rain in a year, but only the
    # second gets it in one season, which grows a fuel load and then dries it.
    precip_seasonality: Optional[float] = None

    def precip_percentile(self, current_90d: float) -> Optional[float]:
        """Where the rain of the last 90 days sits among past years, 0 to 1."""
        if len(self.precip_90d_history) < 3:
            return None
        below = sum(1 for total in self.precip_90d_history if total <= current_90d)
        return below / len(self.precip_90d_history)


async def fetch_climate(latitude: float, longitude: float) -> Optional[Climate]:
    key = geo_key(latitude, longitude, precision=1)
    cached = _cache.get(key)
    if cached is not None:
        return cached

    # The archive runs about five days behind. The 120 extra days let the oldest 90-day
    # window reach back past the start of the oldest year.
    end = date.today() - timedelta(days=7)
    start = end - timedelta(days=365 * YEARS + 120)
    answer = await try_json(
        f"Climate archive at ({latitude}, {longitude})", ARCHIVE_API,
        {
            "latitude": latitude,
            "longitude": longitude,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "daily": "temperature_2m_max,precipitation_sum",
            "timezone": "UTC",
        },
        timeout=45.0,
    )
    daily = (answer or {}).get("daily") or {}
    dates = [date.fromisoformat(day) for day in daily.get("time") or []]
    if not dates:
        return None

    tmax = _same_season(dates, daily.get("temperature_2m_max") or [])
    rain = list(zip(dates, daily.get("precipitation_sum") or []))
    measured = [(day, mm) for day, mm in rain if mm is not None]
    climate = Climate(
        years=YEARS,
        tmax_seasonal_mean=mean(tmax),
        tmax_seasonal_p90=percentile(tmax, 0.90),
        tmax_seasonal_p98=percentile(tmax, 0.98),
        precip_90d_history=_past_90_day_totals({day: mm or 0.0 for day, mm in rain}),
        annual_precip_mean=(
            round(sum(mm for _, mm in measured) / len(measured) * 365.0, 1) if measured else None
        ),
        precip_seasonality=_seasonality(measured),
    )
    _cache.set(key, climate)
    return climate


def _same_season(dates: list[date], values: list[Optional[float]]) -> list[float]:
    """The values from around today's date, in every year."""
    today = date.today().timetuple().tm_yday

    def days_away(day: date) -> int:
        gap = abs(day.timetuple().tm_yday - today)
        return min(gap, 365 - gap)  # late December is close to early January

    return [v for day, v in zip(dates, values) if v is not None and days_away(day) <= SEASON_DAYS]


def _past_90_day_totals(rain: dict[date, float]) -> list[float]:
    """Rain in the 90 days up to today's date in each past year that has enough of them."""
    today = date.today()
    totals = []
    for years_back in range(1, YEARS + 1):
        year = today.year - years_back
        try:
            last = today.replace(year=year)
        except ValueError:  # 29 February
            last = today.replace(year=year, day=28)
        days = [last - timedelta(days=offset) for offset in range(90)]
        present = [rain[day] for day in days if day in rain]
        if len(present) >= 60:
            totals.append(sum(present))
    return totals


def _seasonality(measured: list[tuple[date, float]]) -> Optional[float]:
    # Daily means, not totals, so that months of different lengths compare fairly.
    by_month = defaultdict(list)
    for day, mm in measured:
        by_month[day.month].append(mm)
    if len(by_month) < 12:
        return None
    means = [sum(values) / len(values) for values in by_month.values()]
    average = sum(means) / len(means)
    if average <= 0:
        return None
    return round((max(means) - min(means)) / average, 3)
