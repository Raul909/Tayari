"""
Tsunami: a low coast that a wave could reach, and an earthquake that could send one.

A place must be near the sea, low enough for water to reach, and facing faults that can raise
a wave. If any of these is missing there is no card. Tayari is not a tsunami warning centre:
that is a siren or a message from the authorities. This tells a household on the coast, long
before, that it lives in the zone and must know the way uphill.
"""

from datetime import datetime, timezone
from typing import Optional

from app.hazards.assessors.base import SUSCEPTIBILITY_FLOOR, build_risk
from app.hazards.context import HazardContext
from app.hazards.scoring import clamp01, indicator, ramp
from app.models.hazards import HazardEvent, HazardRisk, HazardType

hazard = HazardType.TSUNAMI

# An earthquake raises a dangerous wave when it is large and shallow. Smaller than about M6.5,
# or deeper than about 70 km, it does not move the sea floor enough.
TSUNAMIGENIC_MIN_MAGNITUDE = 6.5
TSUNAMIGENIC_MAX_DEPTH_KM = 70.0
ACTIVE_WINDOW_HOURS = 12.0

MAX_INUNDATION_ELEVATION_M = 40.0
MAX_COASTAL_DISTANCE_KM = 25.0

READINESS_CAP = 0.30


def _live_threat(quakes: list[HazardEvent]) -> tuple[float, Optional[HazardEvent]]:
    """The earthquake of the last few hours most able to raise a wave, and its score."""
    now = datetime.now(timezone.utc)
    best_score, best = 0.0, None
    for quake in quakes:
        if (quake.magnitude or 0) < TSUNAMIGENIC_MIN_MAGNITUDE:
            continue
        if quake.depth_km is not None and quake.depth_km > TSUNAMIGENIC_MAX_DEPTH_KM:
            continue
        if quake.occurred_at is None:
            continue
        age_hours = (now - quake.occurred_at).total_seconds() / 3600.0
        if age_hours > ACTIVE_WINDOW_HOURS:
            continue
        magnitude_score = ramp(quake.magnitude, TSUNAMIGENIC_MIN_MAGNITUDE, 8.5)
        recency = clamp01(1.0 - age_hours / ACTIVE_WINDOW_HOURS)
        score = clamp01(0.55 + 0.45 * magnitude_score) * (0.5 + 0.5 * recency)
        if score > best_score:
            best_score, best = score, quake
    return best_score, best


def assess(ctx: HazardContext) -> Optional[HazardRisk]:
    terrain = ctx.terrain
    coast_km = terrain.distance_to_coast_km
    elevation = terrain.elevation_m

    if coast_km is None:
        return None
    if elevation is not None and elevation > MAX_INUNDATION_ELEVATION_M:
        return None
    if coast_km > MAX_COASTAL_DISTANCE_KM:
        return None

    coastal_factor = 1.0 - ramp(coast_km, 0.0, MAX_COASTAL_DISTANCE_KM)
    elevation_factor = (
        1.0 - ramp(elevation, 10.0, MAX_INUNDATION_ELEVATION_M) if elevation is not None else 0.6
    )

    # Without faults there is no wave: the Baltic coast is flat, low and safe. They have to be
    # looked for across the whole ocean, though. In 2004 Chennai, where the ground hardly ever
    # shakes, lost hundreds of people to an earthquake 1,500 km away.
    history = ctx.seismic
    if history is None:
        return None
    source_factor = clamp01(
        0.65 * ramp(float(history.distant_great_quakes), 1.0, 40.0)
        + 0.35 * ramp(history.max_magnitude or 0.0, 6.5, 8.5)
    )

    susceptibility = clamp01(coastal_factor * elevation_factor * source_factor)
    if susceptibility < SUSCEPTIBILITY_FLOOR:
        return None

    trigger_score, trigger = _live_threat(ctx.recent_quakes or [])
    score = max(susceptibility * READINESS_CAP, trigger_score * susceptibility + trigger_score * 0.3)

    if trigger is not None:
        headline = (
            f"M{trigger.magnitude:.1f} offshore earthquake {trigger.distance_km:.0f} km away — "
            f"check official tsunami warnings now"
        )
        summary = (
            f"{trigger.title}. An earthquake of this size and depth near the coast can "
            f"generate a tsunami. Do not wait for a wave to be visible and do not wait for "
            f"this page: if the ground shook hard enough that standing was difficult, move "
            f"inland and uphill immediately, then follow your national warning centre."
        )
    else:
        headline = "In a coastal zone that a tsunami could reach"
        summary = (
            "No tsunami threat is active. This location is flagged because it sits low and "
            "close to a coast in a seismically capable region, which means the response has "
            "to be decided in advance — after the shaking starts there are only minutes. "
            "Know your route to high ground before you need it."
        )

    indicators = [
        indicator("Distance to coast", f"{coast_km:.0f} km" if coast_km >= 1 else "<1 km"),
        indicator(
            "Ground elevation",
            f"{elevation:.0f} m" if elevation is not None else "unknown",
            detail="Water can reach well beyond the shoreline where land is this low"
            if elevation is not None and elevation <= 15
            else None,
        ),
        indicator(
            "Tsunami-capable earthquakes nearby",
            f"{history.distant_great_quakes}",
            detail=f"M7.5+ within {history.distant_radius_km:,} km since 1900",
        ),
    ]
    if history.max_magnitude:
        indicators.append(
            indicator(
                "Largest earthquake within 300 km",
                f"M{history.max_magnitude:.1f}",
                detail=f"{history.max_event_year}" if history.max_event_year else None,
            )
        )

    return build_risk(
        hazard=hazard,
        score=score,
        susceptibility=susceptibility,
        headline=headline,
        summary=summary,
        indicators=indicators,
        events=[trigger] if trigger else [],
        confidence=0.55,
        event_driven=trigger is not None,
        lead_time="Minutes to hours after a rupture — prepare in advance",
        note=(
            "Tayari is not a tsunami warning centre. For a live threat, follow your national "
            "warning authority; this card exists to make sure you know in advance that you "
            "are in an exposed zone."
        ),
    )
