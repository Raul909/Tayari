"""The state of a basin's river: its flow, the rain above it, and what that means."""

import asyncio
import logging
from datetime import date, datetime
from typing import Optional

from app.basins.impact import compute_impact
from app.hazards.feeds.rivers import fetch_river_discharge
from app.hazards.feeds.weather import DailyRain, fetch_rainfall
from app.hazards.flood_model import compute_flood_risk
from app.models.schemas import (
    BasinConfig, BasinSummary, DailyDischarge, FloodRiskScore, ImpactAssessment,
)

logger = logging.getLogger(__name__)

# The last summary of each basin that had a flow in it. The list shows this when a feed fails,
# because a dash where a river was yesterday looks like the river is gone.
_last_good: dict[str, BasinSummary] = {}


async def fetch_river_and_rain(
    basin: BasinConfig, forecast_days: int = 3, river_past_days: int = 7, rain_past_days: int = 7,
) -> tuple[list[DailyDischarge], list[DailyRain]]:
    """The flow at the gauge and the rain upstream of it, day by day. Raises when a feed fails."""
    gauge, upstream = basin.gauge_point, basin.upstream_point
    return await asyncio.gather(
        fetch_river_discharge(gauge.latitude, gauge.longitude, forecast_days, river_past_days),
        fetch_rainfall(upstream.latitude, upstream.longitude, forecast_days, rain_past_days),
    )


def assess(
    basin: BasinConfig, river: list[DailyDischarge], rain: list[DailyRain],
) -> tuple[FloodRiskScore, ImpactAssessment]:
    risk = compute_flood_risk(basin, river, rain)
    return risk, compute_impact(basin.id, risk.risk_level)


def latest_flow(river: list[DailyDischarge]) -> Optional[float]:
    """The last flow in the series, forecast days included."""
    return next((d.discharge_mean for d in reversed(river) if d.discharge_mean is not None), None)


def flow_today(river: list[DailyDischarge]) -> Optional[float]:
    today = date.today()
    return next(
        (d.discharge_mean for d in river if d.date == today and d.discharge_mean is not None), None
    )


def summary_of(
    basin: BasinConfig, risk: Optional[FloodRiskScore] = None, flow: Optional[float] = None,
) -> BasinSummary:
    """The basin as the list shows it. Without a risk it has a name and a place, and no state."""
    summary = BasinSummary(
        id=basin.id,
        name=basin.name,
        river=basin.river,
        country=basin.country,
        latitude=basin.gauge_point.latitude,
        longitude=basin.gauge_point.longitude,
        languages=basin.languages,
    )
    if risk is not None:
        summary.current_risk = risk.risk_level
        summary.current_discharge = flow
        summary.flood_probability = risk.probability
        summary.last_updated = datetime.utcnow()
    return summary


async def summarize(basin: BasinConfig) -> BasinSummary:
    """Never raises: the list always has all eight basins."""
    try:
        # A month back, because GloFAS is days late for some gauges (the White Nile at Bor),
        # and a short window then comes back empty.
        river, rain = await fetch_river_and_rain(basin, river_past_days=30, rain_past_days=14)
        flow = latest_flow(river)
        summary = summary_of(basin, compute_flood_risk(basin, river, rain), flow)
        if flow is not None:
            _last_good[basin.id] = summary
        return summary
    except Exception as e:  # noqa: BLE001
        logger.error(f"Error fetching data for basin {basin.id}: {e}")
        return _last_good.get(basin.id) or summary_of(basin)
