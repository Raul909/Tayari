"""
What the assessors share.

An assessor is a function from what is known about a place to a risk, or to None when the
hazard cannot happen there. A landlocked city gets no tsunami card, not a green one: green
says "we are watching this", and seven such cards hide the one that matters.
"""

from datetime import datetime, timezone
from typing import Optional

from app.hazards.registry import meta
from app.hazards.scoring import clamp01, to_risk_level
from app.models.hazards import HazardEvent, HazardIndicator, HazardRisk, HazardType


# A hazard less likely than this gets no card. It is low on purpose: it drops the impossible
# (a tsunami in Chad), and does not hide the merely unlikely.
SUSCEPTIBILITY_FLOOR = 0.08


def build_risk(
    hazard: HazardType,
    score: float,
    susceptibility: float,
    headline: str,
    summary: str = "",
    indicators: Optional[list[HazardIndicator]] = None,
    events: Optional[list[HazardEvent]] = None,
    confidence: float = 0.6,
    lead_time: Optional[str] = None,
    event_driven: bool = True,
    degraded: bool = False,
    note: Optional[str] = None,
) -> HazardRisk:
    """The risk card, with what the registry already knows about the hazard filled in."""
    m = meta(hazard)
    score = clamp01(score)
    return HazardRisk(
        hazard=hazard,
        label=m.label,
        icon=m.icon,
        risk_level=to_risk_level(score),
        score=round(score, 3),
        susceptibility=round(clamp01(susceptibility), 3),
        headline=headline,
        summary=summary,
        indicators=indicators or [],
        onset=m.onset,
        lead_time=lead_time if lead_time is not None else m.lead_time,
        confidence=round(clamp01(confidence), 2),
        data_sources=m.data_sources,
        events=events or [],
        event_driven=event_driven,
        degraded=degraded,
        note=note,
        assessed_at=datetime.now(timezone.utc),
    )

