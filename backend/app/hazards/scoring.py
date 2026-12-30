"""
The one scale every hazard is scored on.

Cubic metres a second, magnitudes, degrees and rain percentiles all have to become the same
0 to 1, or nobody could say which hazard to worry about first.
"""

from typing import Optional

from app.models.hazards import HazardIndicator
from app.models.schemas import RiskLevel

# One table for all nine, so that HIGH heat and HIGH flood mean the same to a reader.
EXTREME_AT = 0.75
HIGH_AT = 0.50
MODERATE_AT = 0.25


def to_risk_level(score: float) -> RiskLevel:
    if score >= EXTREME_AT:
        return RiskLevel.EXTREME
    if score >= HIGH_AT:
        return RiskLevel.HIGH
    if score >= MODERATE_AT:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


RISK_ORDER = {
    RiskLevel.LOW: 0,
    RiskLevel.MODERATE: 1,
    RiskLevel.HIGH: 2,
    RiskLevel.EXTREME: 3,
}


def ramp(value: float, low: float, high: float) -> float:
    """
    0 at `low`, 1 at `high`, and a straight line between. Where "uncomfortable" becomes
    "dangerous" is a judgement, and a fancier curve would only pretend to know better.
    """
    if high <= low:
        return 0.0
    return max(0.0, min(1.0, (value - low) / (high - low)))


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def indicator(
    label: str, value: str, detail: Optional[str] = None, trend: Optional[str] = None
) -> HazardIndicator:
    return HazardIndicator(label=label, value=value, detail=detail, trend=trend)


def trend_word(delta: float, deadband: float = 0.0) -> str:
    if delta > deadband:
        return "rising"
    if delta < -deadband:
        return "falling"
    return "steady"
