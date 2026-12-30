"""
Earthquakes: how shaky this ground is, and what has just shaken it.

Nobody can predict an earthquake, so this never claims to. Two things can be said truthfully:
how often and how hard the ground here has shaken before, which decides whether buildings will
stand, and what happened nearby in the last weeks, because a large earthquake brings
aftershocks. The score rises above everyday readiness only for one that has already happened.
"""

import math
from datetime import datetime, timezone
from typing import Optional

from app.hazards.assessors.base import SUSCEPTIBILITY_FLOOR, build_risk
from app.hazards.context import HazardContext
from app.hazards.scoring import clamp01, indicator, ramp
from app.models.hazards import HazardEvent, HazardRisk, HazardType

hazard = HazardType.EARTHQUAKE

# The most a place scores on an ordinary day. It keeps Tokyo at MODERATE, and leaves HIGH and
# EXTREME to mean that something has happened.
READINESS_CAP = 0.34

AFTERSHOCK_WINDOW_DAYS = 14


def _shaking_intensity(magnitude: float, distance_km: float, depth_km: Optional[float]) -> float:
    """
    Roughly how strongly an earthquake was felt here, 0 to 1. Only good for telling which
    mattered most, so it is never shown to anyone.
    """
    hypo = math.sqrt(distance_km**2 + ((depth_km or 10.0) ** 2))
    reach_km = 10.0 * (10 ** (0.5 * (magnitude - 4.0)))
    attenuation = 1.0 / (1.0 + (hypo / max(reach_km, 5.0)) ** 1.6)
    return clamp01(ramp(magnitude, 3.0, 7.5) * attenuation)


def _most_felt(quakes: list[HazardEvent], now: datetime) -> tuple[float, Optional[HazardEvent]]:
    """The recent earthquake that matters most here, and its score."""
    best_score, best = 0.0, None
    for quake in quakes:
        if quake.magnitude is None:
            continue
        felt = _shaking_intensity(quake.magnitude, quake.distance_km or 0.0, quake.depth_km)
        age_days = (
            (now - quake.occurred_at).total_seconds() / 86400.0
            if quake.occurred_at
            else AFTERSHOCK_WINDOW_DAYS
        )
        # Aftershocks fade fast: after two weeks the earthquake is history.
        recency = clamp01(1.0 - (age_days / AFTERSHOCK_WINDOW_DAYS))
        score = felt * (0.45 + 0.55 * recency)
        if score > best_score:
            best_score, best = score, quake
    return best_score, best


def assess(ctx: HazardContext) -> Optional[HazardRisk]:
    history = ctx.seismic
    quakes = ctx.recent_quakes or []

    if history is None and not quakes:
        return None

    # What the record says about this ground.
    susceptibility = 0.0
    rate = 0.0
    if history is not None:
        rate = history.annual_rate_m45
        # On a log scale, because the range is vast: one in 50 years on old, stable ground, and
        # five a year where plates meet.
        rate_score = ramp(math.log10(rate + 1e-3), -1.7, 0.7)
        magnitude_score = ramp(history.max_magnitude or 0.0, 5.0, 8.0)
        susceptibility = clamp01(0.55 * rate_score + 0.45 * magnitude_score)

    if susceptibility < SUSCEPTIBILITY_FLOOR and not quakes:
        return None

    now = datetime.now(timezone.utc)
    recent_score, strongest = _most_felt(quakes, now)
    readiness = susceptibility * READINESS_CAP
    score = max(readiness, recent_score)
    # Whether the card is about something that happened. It decides which advice is shown:
    # "treat cracked buildings as unsafe" is alarming nonsense on an ordinary day. A tremor
    # alone is not enough, because a distant M2.6 changes nothing.
    event_driven = recent_score > readiness

    felt_recently = [q for q in quakes if (q.magnitude or 0) >= 4.0]
    if strongest is not None and recent_score >= 0.25:
        when = _relative_time(strongest.occurred_at, now)
        headline = (
            f"M{strongest.magnitude:.1f} earthquake {strongest.distance_km:.0f} km away, {when}"
        )
        summary = (
            f"{strongest.title}. Aftershocks are normal after an event this size and can "
            f"bring down structures the first shock weakened. Treat damaged buildings as "
            f"unsafe until someone qualified has looked at them."
        )
    elif history is not None and susceptibility >= 0.4:
        headline = "Seismically active area — no significant recent activity"
        summary = (
            f"No forecast of earthquakes is possible anywhere in the world, including here. "
            f"What is known is the record: {history.count_m45:,} magnitude 4.5+ earthquakes "
            f"within {history.radius_km} km since {history.since_year}"
        )
        if history.max_magnitude:
            summary += f", the largest an M{history.max_magnitude:.1f}"
            if history.max_event_year:
                summary += f" in {history.max_event_year}"
        summary += ". That makes preparation, not prediction, the thing that saves lives here."
    else:
        headline = "Low earthquake activity in the historical record"
        summary = (
            "This area has seen little significant seismic activity in the instrumental "
            "record. Earthquakes remain possible everywhere, but they are not a leading "
            "risk here."
        )

    indicators = []
    if history is not None:
        indicators.append(
            indicator(
                f"M4.5+ within {history.radius_km} km",
                f"{history.count_m45:,}",
                detail=f"since {history.since_year} — about {rate:.1f} per year",
            )
        )
        if history.max_magnitude:
            detail = history.max_event_place or None
            if history.max_event_year:
                detail = f"{history.max_event_year}" + (f" — {detail}" if detail else "")
            indicators.append(
                indicator("Largest on record", f"M{history.max_magnitude:.1f}", detail=detail)
            )
    indicators.append(
        indicator(
            "Last 30 days",
            f"{len(quakes)} event{'s' if len(quakes) != 1 else ''}",
            detail=(
                f"{len(felt_recently)} at magnitude 4.0 or above"
                if felt_recently
                else "none at magnitude 4.0 or above"
            ),
        )
    )

    return build_risk(
        hazard=hazard,
        score=score,
        susceptibility=susceptibility,
        headline=headline,
        summary=summary,
        indicators=indicators,
        events=quakes[:5],
        # Sure of what was recorded, which says nothing about the next one.
        confidence=0.9 if history is not None else 0.6,
        event_driven=event_driven,
        lead_time="No forecast is possible — this is a readiness score",
        degraded=history is None,
        note=(
            "Historical seismicity is unavailable, so this reflects recent events only."
            if history is None
            else None
        ),
    )


def _relative_time(when: Optional[datetime], now: datetime) -> str:
    if when is None:
        return "recently"
    hours = (now - when).total_seconds() / 3600.0
    if hours < 1:
        return "in the last hour"
    if hours < 24:
        return f"{int(hours)} hour{'s' if int(hours) != 1 else ''} ago"
    days = int(hours / 24)
    return f"{days} day{'s' if days != 1 else ''} ago"
