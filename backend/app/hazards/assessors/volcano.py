"""
Volcanoes: how near one is, how recently it erupted, and whether it is erupting now.

This is the one hazard underground that gives warning: unrest builds for days or weeks, and
observatories publish what they see. So "is it doing something right now?" has a real answer,
and the card leads with it. A volcano that last erupted 6,000 years ago is not the same
neighbour as one that erupted last year, so the date counts as much as the distance.
"""

from datetime import datetime, time, timezone
from typing import Optional

from app.hazards.assessors.base import SUSCEPTIBILITY_FLOOR, build_risk
from app.hazards.context import HazardContext
from app.hazards.feeds.eruptions import Eruption
from app.hazards.scoring import clamp01, indicator, ramp
from app.hazards.volcano_catalog import NearbyVolcano
from app.models.hazards import HazardEvent, HazardRisk, HazardType

hazard = HazardType.VOLCANO

# Further than this only ash arrives, which is a much smaller problem.
MAX_RELEVANT_DISTANCE_KM = 100.0
READINESS_CAP = 0.28


def _eruption_recency(eruption: Eruption) -> float:
    """How much an eruption that has ended still matters, 0 to 1."""
    when = eruption.reference_date
    if when is None:
        return 0.4
    months = (datetime.now(timezone.utc).date() - when).days / 30.44
    if months <= 6:
        return 1.0
    if months <= 12:
        return 0.8
    if months <= 24:
        return 0.6
    return 0.45


def _recency_weight(last_eruption_year: Optional[int]) -> float:
    """
    How much a volcano's past counts. The steps are coarse on purpose: a year in the catalogue
    may be an eruption people watched, or a date from old rock that is centuries out.
    """
    if last_eruption_year is None:
        return 0.25  # it has erupted, nobody knows when
    if last_eruption_year >= 1975:
        return 1.0
    if last_eruption_year >= 1900:
        return 0.8
    if last_eruption_year >= 1500:
        return 0.55
    if last_eruption_year >= 0:
        return 0.35
    return 0.2


def _eruption_that_matters(
    nearby: list[NearbyVolcano], eruptions: list[Eruption]
) -> tuple[Optional[NearbyVolcano], Optional[Eruption]]:
    """
    The volcano to lead with and its eruption: one still erupting, however close another one
    that has stopped may be. `nearby` starts with the volcano that matters most.
    """
    by_volcano = {eruption.volcano_number: eruption for eruption in eruptions}
    found = [
        (nv, by_volcano[nv.volcano.number]) for nv in nearby if nv.volcano.number in by_volcano
    ]
    found.sort(key=lambda pair: not pair[1].continuing)
    return found[0] if found else (None, None)


def _as_event(nv: NearbyVolcano, eruption: Eruption) -> HazardEvent:
    when = eruption.reference_date
    return HazardEvent(
        id=f"gvp-{eruption.volcano_number}",
        hazard=hazard,
        title=f"{eruption.volcano_name} — {eruption.label}",
        latitude=eruption.latitude,
        longitude=eruption.longitude,
        occurred_at=datetime.combine(when, time(), tzinfo=timezone.utc) if when else None,
        distance_km=nv.distance_km,
        url=nv.volcano.url,
        detail=eruption.label,
    )


def assess(ctx: HazardContext) -> Optional[HazardRisk]:
    nearby = [nv for nv in ctx.volcanoes if nv.distance_km <= MAX_RELEVANT_DISTANCE_KM]
    if not nearby:
        return None

    scored: list[tuple[float, NearbyVolcano]] = []
    for nv in nearby:
        proximity = 1.0 - ramp(nv.distance_km, 5.0, MAX_RELEVANT_DISTANCE_KM)
        weight = _recency_weight(nv.volcano.last_eruption_year)
        scored.append((clamp01(proximity * (0.35 + 0.65 * weight)), nv))
    scored.sort(key=lambda pair: pair[0], reverse=True)

    susceptibility, closest = scored[0]
    if susceptibility < SUSCEPTIBILITY_FLOOR:
        return None

    activity_unavailable = "eruptions" in ctx.failed_feeds
    nv, eruption = _eruption_that_matters([nv for _, nv in scored], ctx.eruptions)
    erupting = eruption is not None and eruption.continuing
    proximity = 1.0 - ramp(nv.distance_km, 5.0, MAX_RELEVANT_DISTANCE_KM) if eruption else 0.0

    if erupting:
        score = clamp01(0.45 + 0.5 * proximity)
        vei = f", VEI {eruption.vei}" if eruption.vei is not None else ""
        headline = f"{nv.volcano.name} is erupting — {nv.distance_km:.0f} km away"
        summary = (
            f"The Global Volcanism Program lists {nv.volcano.name} as an ongoing eruption "
            f"({eruption.label}{vei}), last observed "
            f"{eruption.reference_date.strftime('%d %B %Y') if eruption.reference_date else 'recently'}. "
            f"Follow the exclusion zone your volcano observatory has set, keep dust masks for "
            f"ashfall, and stay out of valleys and river channels downstream — lahars move far "
            f"faster than a person can run, even in dry weather."
        )
    elif eruption is not None:
        score = clamp01((0.3 + 0.35 * proximity) * _eruption_recency(eruption))
        headline = f"{nv.volcano.name} was {eruption.label} — {nv.distance_km:.0f} km away"
        summary = (
            f"{nv.volcano.name} is not currently erupting, but the Global Volcanism Program "
            f"records it as {eruption.label}. A volcano that has erupted this recently can do "
            f"so again, usually after days to weeks of detectable unrest — which is time enough "
            f"to act if you already know the evacuation route."
        )
    elif activity_unavailable:
        score = susceptibility * READINESS_CAP
        headline = (
            f"{closest.volcano.name} is {closest.distance_km:.0f} km away — status unavailable"
        )
        summary = (
            f"{closest.volcano.name} is the nearest volcano. The Global Volcanism Program's "
            f"eruption feed could not be reached, so Tayari cannot say whether it is currently "
            f"erupting — check your national volcano observatory if you need certainty."
        )
    else:
        score = susceptibility * READINESS_CAP
        last = closest.volcano.last_eruption_year
        when = (
            f"last erupted in {last}"
            if last and last > 0
            else (f"last erupted around {abs(last)} BCE" if last else "no dated eruption on record")
        )
        headline = f"{closest.volcano.name} is {closest.distance_km:.0f} km away — not erupting"
        summary = (
            f"{closest.volcano.name} ({closest.volcano.type or 'volcano'}, {when}) is the nearest "
            f"volcano and has no eruption in progress. Living near a volcano is mostly a matter of "
            f"knowing the evacuation route and keeping dust masks for ashfall; eruptions are "
            f"usually preceded by days or weeks of detectable unrest."
        )

    indicators = [
        indicator(
            "Nearest volcano",
            closest.volcano.name,
            detail=f"{closest.distance_km:.0f} km away"
            + (f" · {closest.volcano.type}" if closest.volcano.type else ""),
        ),
        indicator(
            "Last known eruption",
            str(closest.volcano.last_eruption_year)
            if closest.volcano.last_eruption_year and closest.volcano.last_eruption_year > 0
            else "Undated / prehistoric",
        ),
        indicator(
            "Volcanoes within 100 km",
            str(len(nearby)),
            detail=", ".join(nv.volcano.name for nv in nearby[:3]) if len(nearby) > 1 else None,
        ),
    ]
    if erupting:
        indicators.append(
            indicator(
                "Eruption in progress",
                nv.volcano.name,
                detail=f"{eruption.label} · Global Volcanism Program",
            )
        )

    return build_risk(
        hazard=hazard,
        score=score,
        susceptibility=susceptibility,
        headline=headline,
        summary=summary,
        indicators=indicators,
        events=[_as_event(nv, eruption)] if eruption else [],
        confidence=0.85 if erupting else 0.6 if eruption else 0.3 if activity_unavailable else 0.7,
        event_driven=erupting,
        degraded=activity_unavailable,
        note=(
            "Eruption status comes from the Smithsonian Global Volcanism Program, which covers "
            "volcanoes with observatory reporting; a quiet entry is not a guarantee of no unrest "
            "at an unmonitored volcano."
        ),
    )
