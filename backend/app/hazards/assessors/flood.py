"""
River flooding at any place on Earth.

There is no flood model here. The one in `hazards/flood_model.py` was checked against real
floods, and a second would give a different answer on a different screen. What a place outside
the eight basins lacks is a flood level, so this takes it from the river's own five-year
record. That is weaker than a level set from real floods, and the card says so.
"""

from typing import Optional

from app.hazards.assessors.base import build_risk
from app.hazards.context import HazardContext
from app.hazards.feeds.rivers import RiverRecord
from app.hazards.feeds.weather import DailyRain
from app.hazards.flood_model import compute_flood_risk
from app.hazards.scoring import indicator, trend_word
from app.models.hazards import HazardRisk, HazardType
from app.models.schemas import BasinConfig, BasinCoordinates, UpstreamPoint

hazard = HazardType.FLOOD


def _as_basin(ctx: HazardContext, record: RiverRecord) -> BasinConfig:
    """This place as the flood model expects a basin, with levels from the river's record."""
    # The flow that fills the channel is where water starts onto the flood plain. The warning
    # level sits at 70% of it: high enough to act on, and still inside the banks.
    bankfull = max(record.bankfull, 0.1)
    return BasinConfig(
        id=f"loc_{ctx.latitude:.3f}_{ctx.longitude:.3f}",
        name="This location",
        river="Nearest modelled river",
        country="",
        gauge_point=BasinCoordinates(latitude=ctx.latitude, longitude=ctx.longitude),
        upstream_point=UpstreamPoint(latitude=ctx.latitude, longitude=ctx.longitude),
        flood_threshold_m3s=bankfull,
        warning_threshold_m3s=max(bankfull * 0.7, 0.05),
        historical_median_m3s=max(record.p50, 0.01),
    )


def assess(ctx: HazardContext) -> Optional[HazardRisk]:
    record = ctx.river_record
    # With no river here, heavy rain can still flood streets. That is on the storm card, next
    # to the rain forecast.
    if not ctx.discharge or record is None or not record.has_river:
        return None

    basin = _as_basin(ctx, record)
    risk = compute_flood_risk(basin, ctx.discharge, _rain_here(ctx))

    features = risk.model_features
    current = features["discharge_current"]
    forecast_max = features["discharge_forecast_max"]
    trend = features["discharge_trend_3d"]
    ratio = features["discharge_flood_ratio"]

    if risk.threshold_exceedance_days is not None:
        days = risk.threshold_exceedance_days
        headline = (
            f"River may reach flood level in {days} day{'s' if days != 1 else ''}"
        )
    elif ratio >= 0.85:
        headline = "River is running close to its flood level"
    elif trend > 0 and ratio >= 0.5:
        headline = "River is rising but still below flood level"
    else:
        headline = "River levels are normal for this location"

    summary = (
        f"Flow is {current:,.0f} m³/s, {ratio * 100:.0f}% of the level at which this river fills "
        f"its channel. The next seven days peak at {forecast_max:,.0f} m³/s."
    )
    if risk.threshold_exceedance_days is not None:
        summary += (
            " Water leaving the channel typically reaches low-lying fields and roads before "
            "it reaches homes, so the time to move livestock and documents is now."
        )

    indicators = [
        indicator(
            "River flow now",
            f"{current:,.0f} m³/s",
            detail=f"{ratio * 100:.0f}% of flood level",
            trend=trend_word(trend, deadband=max(0.01, basin.historical_median_m3s * 0.02)),
        ),
        indicator("Peak in next 7 days", f"{forecast_max:,.0f} m³/s"),
        indicator(
            "Bankfull level (derived)",
            f"{basin.flood_threshold_m3s:,.0f} m³/s",
            detail=f"median annual peak over {record.years} years — about a 1-in-2-year flow",
        ),
        indicator("Rain forecast, next 3 days", f"{features['precip_forecast_3d_total']:.0f} mm"),
    ]

    return build_risk(
        hazard=hazard,
        score=risk.probability,
        # Anywhere on a river is exposed to it, and more so the closer it runs to its flood level.
        susceptibility=min(1.0, 0.35 + 0.65 * min(1.0, ratio)),
        headline=headline,
        summary=summary,
        indicators=indicators,
        confidence=min(risk.confidence, 0.7),
        lead_time="1-7 days",
        note=(
            "Flood thresholds here are derived from this river's own five-year flow record "
            "rather than calibrated against documented floods. The eight monitored basins have "
            "thresholds calibrated event by event and are more reliable."
        ),
    )


def _rain_here(ctx: HazardContext) -> list[DailyRain]:
    """
    Rain at the place itself. A basin's rain is measured upstream, where its water comes from,
    but which land drains to an arbitrary point is not known. This is one reason the card
    claims less confidence.
    """
    if ctx.weather is None:
        return []
    return [
        DailyRain(date=day, precipitation_sum=mm)
        for day, mm in zip(ctx.weather.dates, ctx.weather.precip)
        if mm is not None
    ]
