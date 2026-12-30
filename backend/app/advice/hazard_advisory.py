"""
Advice about one hazard at one place, for one kind of reader.

When the model fails, people get the assessor's own words and the steps in actions.py. Those
are always in English and say so: a machine translation that nobody checked is worse than text
a reader can see is in the wrong language.
"""

import logging
from datetime import datetime, timezone

from app.advice import blocks, llm
from app.advice.actions import actions_for
from app.advice.cache import BUILT_IN_LIFETIME, LIFETIME, AdvisoryCache
from app.advice.readers import ROLE_DESCRIPTIONS
from app.advice.translator import translate_or_fall_back
from app.config import settings
from app.hazards.cache import coalesce, geo_key
from app.hazards.registry import meta
from app.models.hazards import HazardAdvisory, HazardRisk, LocationRef
from app.models.schemas import Language, RiskLevel, UserRole

logger = logging.getLogger(__name__)

_cache = AdvisoryCache()


async def generate_hazard_advisory(
    risk: HazardRisk,
    location: LocationRef,
    role: UserRole = UserRole.GENERAL,
    language: Language = Language.ENGLISH,
) -> HazardAdvisory:
    """Advice on this risk for one kind of reader, in their language. Always returns something."""
    place = geo_key(location.latitude, location.longitude, precision=1)
    key = f"{risk.hazard.value}|{place}|{risk.risk_level.value}|{role.value}|{language.value}"
    if (known := _cache.get(key)) is not None:
        return known

    async def write() -> HazardAdvisory:
        advisory = await _write_or_fall_back(risk, location, role, language)
        _cache.set(key, advisory)
        return advisory

    return await coalesce(f"advisory:{key}", write)


async def _write_or_fall_back(
    risk: HazardRisk, location: LocationRef, role: UserRole, language: Language,
) -> HazardAdvisory:
    if settings.groq_api_key:
        try:
            return await _write(risk, location, role, language)
        except Exception as e:  # noqa: BLE001
            logger.error(f"Hazard advisory generation failed for {risk.hazard.value}: {e}")
    return _built_in(risk, location, role, language)


async def _write(
    risk: HazardRisk, location: LocationRef, role: UserRole, language: Language,
) -> HazardAdvisory:
    english = await llm.complete(
        [{"role": "user", "content": _prompt(risk, location, role)}],
        max_tokens=1024, temperature=0.7,
    )
    text, delivered = english, language
    if language != Language.ENGLISH:
        text, delivered = await translate_or_fall_back(english, language)
    title, body, actions = blocks.split(text)

    now = datetime.now(timezone.utc)
    return HazardAdvisory(
        hazard=risk.hazard,
        risk_level=risk.risk_level,
        latitude=location.latitude,
        longitude=location.longitude,
        place_name=location.name,
        role=role,
        language=delivered,
        requested_language=language,
        title=title or f"{meta(risk.hazard).label} — {risk.risk_level.value}",
        body=body or risk.summary or risk.headline,
        actions=actions or _actions(risk, role),
        ai_generated=True,
        generated_at=now,
        valid_until=now + LIFETIME,
    )


_LEVEL_OPENERS = {
    RiskLevel.EXTREME: "This is the level at which people are hurt. Act now rather than waiting for more certainty.",
    RiskLevel.HIGH: "Conditions are dangerous. The steps below are worth doing today, not tomorrow.",
    RiskLevel.MODERATE: "Worth acting on. Nothing here needs panic, but the preparation below takes an hour and pays for itself.",
    RiskLevel.LOW: "Nothing is happening right now. The steps below are the ones worth having done in advance.",
}


def _built_in(
    risk: HazardRisk, location: LocationRef, role: UserRole, language: Language,
) -> HazardAdvisory:
    body = f"{risk.headline}. {risk.summary}".strip()
    opener = _LEVEL_OPENERS[risk.risk_level]
    if opener not in body:
        body = f"{body} {opener}"

    label, level = meta(risk.hazard).label, risk.risk_level.value.title()
    now = datetime.now(timezone.utc)
    return HazardAdvisory(
        hazard=risk.hazard,
        risk_level=risk.risk_level,
        latitude=location.latitude,
        longitude=location.longitude,
        place_name=location.name,
        role=role,
        language=Language.ENGLISH,
        requested_language=language,
        title=f"{label} — {level} at {location.name or 'your location'}",
        body=body,
        actions=_actions(risk, role),
        ai_generated=False,
        generated_at=now,
        valid_until=now + BUILT_IN_LIFETIME,
    )


def _actions(risk: HazardRisk, role: UserRole) -> list[str]:
    return actions_for(risk.hazard, risk.risk_level, role, has_active_event=risk.event_driven)


def _prompt(risk: HazardRisk, location: LocationRef, role: UserRole) -> str:
    return f"""You are the advisory writer for Tayari, a multi-hazard early-warning system used by people who live with these hazards.

{_situation(risk, location)}

READER: {ROLE_DESCRIPTIONS[role]}. Write in English.

RULES:
1. TITLE — max 10 words, specific to this hazard and this moment. Not a generic label.
2. BODY — 3 to 5 short sentences. Lead with the single most important fact. Turn one or two of the measurements into something a non-expert can feel. Never list all the numbers. No jargon, no panic, no exclamation marks, no emoji.
3. ACTIONS — 3 to 5, ordered by urgency. Each starts with a verb and is doable in the next 24-48 hours with what the reader already has. Tailor them to the reader's role. At most ONE information-seeking action. Banned phrases: "stay informed", "be prepared", "monitor the situation", "stay tuned", "remain vigilant".
4. Match the tone to the risk level. At LOW, say plainly that nothing is happening and keep the actions to preparation worth doing anyway — do not manufacture urgency.
5. Never claim this hazard has been predicted if the situation says it cannot be forecast. Write about readiness and about what has already happened.
6. Never tell the reader to ignore an official warning from their own authorities.

Format your response EXACTLY as:
TITLE: [title]
BODY: [body paragraph]
ACTIONS:
- [action 1]
- [action 2]
- [action 3]
"""


def _situation(risk: HazardRisk, location: LocationRef) -> str:
    """
    The hazard, in the terms its reader will see. Only what the assessor found is listed: given
    an empty wind speed for an earthquake, a model writes something fluent, specific and false.
    """
    m = meta(risk.hazard)
    where = location.name or f"{location.latitude:.2f}, {location.longitude:.2f}"
    if location.country:
        where = f"{where}, {location.country}"

    lines = [
        f"HAZARD: {m.label} at {where}, {datetime.now(timezone.utc):%d %b %Y}",
        f"- Risk level: {risk.risk_level.value} (score {risk.score:.2f} of 1.00)",
        f"- Assessment: {risk.headline}",
        f"- How fast it arrives: {m.onset.value} | Warning time: {risk.lead_time or m.lead_time}",
    ]
    if not m.forecastable:
        lines.append(
            "- IMPORTANT: this hazard cannot be forecast. Do not write anything that "
            "implies a prediction, a timing, or a probability of it happening."
        )
    if risk.indicators:
        lines.append("MEASUREMENTS:")
        for ind in risk.indicators:
            detail = f" ({ind.detail})" if ind.detail else ""
            lines.append(f"- {ind.label}: {ind.value}{detail}")
    if risk.events:
        lines.append("RECENT EVENTS:")
        for event in risk.events[:3]:
            when = event.occurred_at.strftime("%d %b %H:%M UTC") if event.occurred_at else "recently"
            distance = f", {event.distance_km:.0f} km away" if event.distance_km is not None else ""
            lines.append(f"- {event.title}{distance} — {when}")
    if risk.summary:
        lines.append(f"CONTEXT: {risk.summary}")
    return "\n".join(lines)


def sms_text(advisory: HazardAdvisory, limit: int = 480) -> str:
    """
    The advisory as one SMS. A long one loses whole steps from the end: "move livestock to hi"
    is worse than one step fewer.
    """
    text = f"{advisory.title}\n\n{advisory.body}"
    for action in advisory.actions:
        longer = f"{text}\n• {action}"
        if len(longer) > limit:
            break
        text = longer
    return text[:limit]
