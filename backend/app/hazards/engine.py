"""
A place in, the risk of every hazard there out.

The assessors decide what is true. This decides what people see first, which matters nearly
as much: a list of nine hazards in alphabetical order hides the flood that arrives tomorrow.
"""

import logging
from datetime import datetime, timezone
from typing import Optional

from app.hazards.assessors import ASSESSORS
from app.hazards.context import HazardContext, build_context
from app.hazards.country_languages import languages_for
from app.hazards.registry import meta
from app.hazards.scoring import RISK_ORDER
from app.models.hazards import HazardRisk, LocationHazardProfile, LocationRef, Onset
from app.models.schemas import RiskLevel

logger = logging.getLogger(__name__)

# These leave people minutes or hours to decide, so they move up when they are live.
URGENT_ONSETS = {Onset.INSTANT, Onset.MINUTES, Onset.HOURS}


async def assess_location(
    latitude: float,
    longitude: float,
    place: Optional[LocationRef] = None,
    ctx: Optional[HazardContext] = None,
) -> LocationHazardProfile:
    """Every hazard at a place, most urgent first."""
    if ctx is None:
        ctx = await build_context(latitude, longitude)

    risks, screened_out = [], []
    for assessor in ASSESSORS:
        try:
            risk = assessor.assess(ctx)
        except Exception:  # noqa: BLE001
            # A bug in one hazard costs its own card. An empty page in an emergency is worse.
            logger.exception(f"Assessor '{assessor.hazard.value}' failed at ({latitude}, {longitude})")
            continue
        if risk is None:
            screened_out.append(assessor.hazard)
        else:
            risks.append(risk)

    location = place or LocationRef(latitude=latitude, longitude=longitude)
    location.terrain = ctx.terrain
    return LocationHazardProfile(
        location=location,
        **_ranked(risks, place),
        screened_out=screened_out,
        languages=languages_for(location.country_code),
        generated_at=datetime.now(timezone.utc),
        partial=ctx.partial,
    )


def fill_from_previous(
    fresh: LocationHazardProfile, previous: LocationHazardProfile
) -> LocationHazardProfile:
    """
    Put back, from the last complete profile, the hazards a failed feed took out of this one.

    Without this a place that shows eight hazards would suddenly show two, and look calmer
    than it is. What is put back is marked `degraded` and says when it was assessed. What the
    fresh profile did assess always stays.
    """
    when = previous.generated_at.strftime("%d %b %H:%M UTC")
    missing = set(fresh.screened_out) - {risk.hazard for risk in fresh.hazards}
    restored = [
        old.model_copy(update={
            "degraded": True,
            "note": f"Live data is unavailable. This is the last assessment, from {when}.",
        })
        for old in previous.hazards if old.hazard in missing
    ]
    if not restored:
        return fresh

    back = {risk.hazard for risk in restored}
    return fresh.model_copy(update={
        **_ranked(fresh.hazards + restored, fresh.location),
        "screened_out": [hazard for hazard in fresh.screened_out if hazard not in back],
    })


def _ranked(risks: list[HazardRisk], place: Optional[LocationRef]) -> dict:
    """The fields of a profile that follow from which risk comes first."""
    risks = sorted(risks, key=_urgency)
    return {
        "hazards": risks,
        "top_hazard": risks[0].hazard if risks else None,
        "overall_risk": max(
            (risk.risk_level for risk in risks), key=RISK_ORDER.get, default=RiskLevel.LOW
        ),
        "headline": _headline(risks, place),
    }


def _urgency(risk: HazardRisk) -> tuple:
    """
    Sorts by level, then by score. A landslide and a drought can both score 0.4, and only one
    of them can happen tonight, so sudden hazards get a small bonus. Then comes whichever this
    place is more exposed to.
    """
    sudden = meta(risk.hazard).onset in URGENT_ONSETS and risk.score >= 0.25
    return (
        -RISK_ORDER[risk.risk_level],
        -(risk.score + (0.08 if sudden else 0.0)),
        -risk.susceptibility,
    )


def _headline(risks: list[HazardRisk], place: Optional[LocationRef]) -> str:
    """One line for the whole place."""
    where = place.name if place and place.name else "this location"
    if not risks:
        return f"No hazards could be assessed for {where} right now."

    elevated = [risk for risk in risks if risk.risk_level != RiskLevel.LOW]
    if not elevated:
        return (
            f"Nothing elevated at {where}. {len(risks)} hazard"
            f"{'s are' if len(risks) != 1 else ' is'} being monitored here."
        )
    top = elevated[0]
    if len(elevated) == 1:
        return f"{top.label} is the active concern at {where} — {top.headline}"
    return f"{top.label} leads {len(elevated)} elevated hazards at {where} — {top.headline}"
