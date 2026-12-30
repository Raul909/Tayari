"""
Wildfire weather: heat, dry air, wind, and something dry to burn.

This is the weather that turns a small fire into one that crosses a valley, not a list of
fires. Seeing those takes satellite data that needs a key, and the card says so. The score
starts from the Chandler Burning Index, which fire services have used for decades. Then it
asks whether this place has anything to burn: a desert has nothing, a rainforest never dries,
and the danger is in between, where a wet season grows plants and a dry one cures them.
"""

from typing import Optional

from app.hazards.assessors.base import SUSCEPTIBILITY_FLOOR, build_risk
from app.hazards.context import HazardContext
from app.hazards.feeds.weather import Weather
from app.hazards.scoring import clamp01, indicator, ramp
from app.models.hazards import HazardRisk, HazardType

hazard = HazardType.WILDFIRE

# The published index calls 50 moderate and 97.5 extreme. Used directly those made our EXTREME
# too easy to reach, so it takes conditions well past them.
CBI_MODERATE = 55.0
CBI_EXTREME = 125.0

WET_DAY_MM = 1.0


def _chandler_burning_index(temp_c: float, humidity_pct: float) -> float:
    """The published formula, from temperature (°C) and relative humidity (%)."""
    rh = max(0.0, min(100.0, humidity_pct))
    return max(
        0.0,
        (((110.0 - 1.373 * rh) - 0.54 * (10.20 - temp_c)) * (124.0 * 10.0 ** (-0.0142 * rh))) / 60.0,
    )


def assess(ctx: HazardContext) -> Optional[HazardRisk]:
    weather = ctx.weather
    if weather is None:
        return None

    tmax_future = weather.future(weather.tmax)
    rh_future = weather.future(weather.rh_min)
    wind_future = weather.future(weather.wind_max)
    if not tmax_future or not rh_future:
        return None

    # Does anything grow here, and then dry out?
    annual_rain = ctx.climate.annual_precip_mean if ctx.climate else None
    if annual_rain is None:
        fuel_factor = 0.5
    else:
        # Enough rain to grow something, and not so much that it never dries.
        amount = clamp01(
            ramp(annual_rain, 100.0, 400.0) * (1.0 - ramp(annual_rain, 1600.0, 3200.0))
        )
        # Rain spread over the whole year keeps the land green. The same rain in one season grows
        # plants and then dries them, as in every place on Earth known for its fires.
        seasonality = ctx.climate.precip_seasonality if ctx.climate else None
        season_factor = 0.5 if seasonality is None else ramp(seasonality, 0.4, 1.8)
        fuel_factor = clamp01(amount * (0.3 + 0.7 * season_factor))

    last_30_days = weather.past(weather.precip, 30)
    dryness = sum(1 for mm in last_30_days if mm < WET_DAY_MM) / (len(last_30_days) or 1)

    susceptibility = clamp01(0.25 * dryness + 0.75 * fuel_factor)
    if susceptibility < SUSCEPTIBILITY_FLOOR:
        return None

    # Is it dry for this place? A hot week gives a high index anywhere, also over green ground,
    # and that once put Amsterdam at EXTREME on a warm afternoon. What burns is what is drier than
    # usual, so the season's missing rain limits the whole score.
    rain_90d = sum(weather.past(weather.precip, 90))
    seasonal_deficit = 0.5
    if ctx.climate is not None:
        percentile = ctx.climate.precip_percentile(rain_90d)
        if percentile is not None:
            seasonal_deficit = clamp01(1.0 - percentile)
        elif ctx.climate.precip_90d_history:
            baseline = sum(ctx.climate.precip_90d_history) / len(ctx.climate.precip_90d_history)
            if baseline > 0:
                seasonal_deficit = clamp01(1.0 - ramp(rain_90d / baseline, 0.2, 1.1))
    # Never zero: even green land burns after a long enough hot spell.
    cured = 0.3 + 0.7 * seasonal_deficit

    # The mean of the three worst days: one hot afternoon between damp ones is not a dry spell.
    worst_three = sorted(map(_chandler_burning_index, tmax_future, rh_future), reverse=True)[:3]
    peak_cbi = worst_three[0]
    sustained_cbi = sum(worst_three) / len(worst_three)
    cbi_score = ramp(sustained_cbi, CBI_MODERATE, CBI_EXTREME)

    peak_wind = max(wind_future) if wind_future else 0.0
    # Wind decides whether people fight a fire or run from it.
    wind_factor = 1.0 + 0.45 * ramp(peak_wind, 20.0, 60.0)

    rain_30d = sum(last_30_days)
    rain_7d = sum(weather.past(weather.precip, 7))
    forecast_rain = sum(weather.future(weather.precip))
    # Rain just past or on its way removes the danger for a while.
    wetting = ramp(rain_7d + forecast_rain, 5.0, 40.0)

    score = clamp01(cbi_score * wind_factor * susceptibility * cured * (1.0 - 0.75 * wetting))

    days_since_rain = _days_since_rain(weather)
    min_rh = min(rh_future)

    if score >= 0.5:
        headline = f"Dangerous fire weather — {peak_wind:.0f} km/h winds, {min_rh:.0f}% humidity"
        summary = (
            f"Hot, dry and windy over the next few days, with no rain in {days_since_rain} days. "
            f"A fire starting in these conditions spreads faster than people can walk. Avoid any "
            f"open flame or machinery that throws sparks, and decide now what you would take."
        )
    elif score >= 0.25:
        headline = "Elevated fire risk in the days ahead"
        summary = (
            f"Conditions are drying out — {days_since_rain} days without rain and humidity "
            f"dropping to {min_rh:.0f}%. Fires that start will be harder to control than usual."
        )
    else:
        headline = "Low fire danger this week"
        summary = (
            f"{rain_30d:.0f} mm of rain in the last month and humidity holding above "
            f"{min_rh:.0f}% keep fire spread unlikely."
        )

    indicators = [
        indicator(
            "Fire weather index",
            f"{sustained_cbi:.0f}",
            detail=f"Chandler Burning Index, worst 3 days (peak {peak_cbi:.0f}) — above 97 is extreme",
        ),
        indicator("Lowest humidity ahead", f"{min_rh:.0f}%"),
        indicator("Peak wind", f"{peak_wind:.0f} km/h"),
        indicator(
            "Days since rain",
            str(days_since_rain),
            detail=f"{rain_30d:.0f} mm in the last 30 days",
        ),
        indicator(
            "Fuel dryness for this season",
            f"{seasonal_deficit * 100:.0f}%",
            detail=f"{rain_90d:.0f} mm over 90 days, against this location's own normal",
        ),
    ]

    return build_risk(
        hazard=hazard,
        score=score,
        susceptibility=susceptibility,
        headline=headline,
        summary=summary,
        indicators=indicators,
        confidence=0.6,
        lead_time="1-7 days",
        note=(
            "This measures fire weather, not active fires. Tayari has no satellite hot-spot "
            "feed; for fires burning right now, your national fire service is the source."
        ),
    )


def _days_since_rain(weather: Weather) -> int:
    """Days in a row, up to yesterday, with less than 1 mm."""
    past = weather.past(weather.precip, 60)
    return next((ago for ago, mm in enumerate(reversed(past)) if mm >= WET_DAY_MM), len(past))
