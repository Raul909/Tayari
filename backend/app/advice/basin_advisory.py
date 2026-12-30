"""
Flood advice for one of the eight rivers that Tayari follows closely.

It knows more than the advice for a place does: the flow against the level that floods this
river, and how many people, schools and clinics are in the way. Advice from the model is also
kept in the database. When the model fails, an old one for the same risk level is served before
the text written by people.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional

from app.advice import blocks, cache, flood_templates, llm, nllb
from app.advice.readers import ROLE_DESCRIPTIONS
from app.advice.translation_checks import without_foreign_letters
from app.advice.translator import translate_or_fall_back
from app.advice.voice_note import attach_voice_note
from app.config import settings
from app.hazards.cache import TTLCache
from app.models.schemas import (
    Advisory, BasinConfig, FloodRiskScore, ImpactAssessment, Language, UserRole,
)

logger = logging.getLogger(__name__)

_MAX_STALE = timedelta(days=7)

_cache = cache.AdvisoryCache()
# Every language is translated from one English text. That costs half as much, and all of them
# say the same thing.
_english_cache = TTLCache(cache.LIFETIME.total_seconds(), max_entries=1024)


async def generate_advisory(
    basin: BasinConfig,
    risk: FloodRiskScore,
    impact: ImpactAssessment,
    role: UserRole = UserRole.GENERAL,
    language: Language = Language.ENGLISH,
) -> Advisory:
    """Advice on this risk for one kind of reader, in their language. Always returns something."""
    key = _cache_key(risk, role, language)
    if (known := _cache.get(key)) is not None:
        return known

    saved = await cache.load_saved(key)
    if saved is not None:
        advisory, age = saved
        if age < cache.LIFETIME:
            _cache.set(key, advisory, age)
            return advisory

    if settings.groq_api_key:
        try:
            advisory = await _write(basin, risk, impact, role, language)
            _cache.set(key, advisory)
            await cache.save(key, advisory)
            return advisory
        except Exception as e:  # noqa: BLE001
            logger.error(f"Groq advisory generation failed: {e}")
            if saved is not None and saved[1] < _MAX_STALE:
                logger.warning(f"Serving stale persisted advisory for {key}")
                return saved[0]

    language, title, body, actions = flood_templates.flood_template(
        basin, risk, impact, role, language
    )
    advisory = _advisory(risk, role, language, title, body, actions, ai_generated=False)
    _cache.set(key, advisory)
    return advisory


def _cache_key(risk: FloodRiskScore, role: UserRole, language: Language) -> str:
    """Rows in the production database have this key: keep its form."""
    return f"{risk.basin_id}_{risk.risk_level}_{role}_{language}"


def _advisory(
    risk: FloodRiskScore, role: UserRole, language: Language,
    title: str, body: str, actions: list[str], ai_generated: bool,
) -> Advisory:
    now = datetime.utcnow()
    return Advisory(
        basin_id=risk.basin_id,
        risk_level=risk.risk_level,
        role=role,
        language=language,
        title=title,
        body=body,
        actions=actions,
        generated_at=now,
        valid_until=now + cache.LIFETIME,
        ai_generated=ai_generated,
    )


async def _write(
    basin: BasinConfig, risk: FloodRiskScore, impact: ImpactAssessment,
    role: UserRole, language: Language,
) -> Advisory:
    english = None if language == Language.ENGLISH else await _known_english(risk, role)
    if english is None:
        english = await llm.complete(
            [{"role": "user", "content": _prompt(basin, risk, impact, role)}],
            max_tokens=1024, temperature=0.7,
        )
        _english_cache.set(_cache_key(risk, role, Language.ENGLISH), english)

    text, language = await _translate(english, language)
    title, body, actions = blocks.split(text)
    advisory = _advisory(
        risk, role, language,
        title or f"Flood Warning — {risk.risk_level.value}",
        (body or text[:500]).strip(),
        actions or ["Monitor official channels for updates"],
        ai_generated=True,
    )
    return await attach_voice_note(advisory)


async def _known_english(risk: FloodRiskScore, role: UserRole) -> Optional[str]:
    """The English text for this situation, if the model has written one lately."""
    key = _cache_key(risk, role, Language.ENGLISH)
    if (known := _english_cache.get(key)) is not None:
        return known
    saved = await cache.load_saved(key)
    if saved is None or saved[1] >= cache.LIFETIME:
        return None
    advisory, age = saved
    english = blocks.join(advisory.title, advisory.body, advisory.actions)
    _english_cache.set(key, english, age.total_seconds())
    return english


async def _translate(english: str, language: Language) -> tuple[str, Language]:
    if language == Language.ENGLISH:
        return english, language
    if nllb.supports(language):
        try:
            text = await nllb.translate(english, language)
            return without_foreign_letters(text, language), language
        except Exception as e:  # noqa: BLE001
            logger.warning(f"NLLB translation failed for {language}; falling back to Groq: {e}")
    return await translate_or_fall_back(
        english, language, has_template=language in flood_templates.LANGUAGES
    )


def _prompt(
    basin: BasinConfig, risk: FloodRiskScore, impact: ImpactAssessment, role: UserRole,
) -> str:
    chances = risk.probabilities_7day
    day_by_day = ", ".join(f"D{day}: {p * 100:.0f}%" for day, p in enumerate(chances, start=1))
    peak_day = f"Day {chances.index(max(chances)) + 1}" if chances else "unknown"
    days_left = risk.threshold_exceedance_days
    if days_left is None:
        days_left = "not expected in forecast window"

    return f"""You are the advisory writer for Tayari, a flood early-warning system for East Africa.
SITUATION — {basin.name} ({basin.river}, {basin.country}), {datetime.utcnow():%d %b %Y}:
- Risk level: {risk.risk_level.value} | Probability of flooding (next 3 days): {risk.probability * 100:.0f}%
- Day-by-day probability (next 7 days): {day_by_day}
- Highest-risk day: {peak_day} | Estimated days until flood threshold is crossed: {days_left}

RIVER BEHAVIOUR:
{_river_behaviour(risk.model_features or {})}

EXPOSURE (within the {impact.flood_zone_km} km flood zone):
- {impact.estimated_population_at_risk:,} people, {impact.schools_at_risk} schools, {impact.clinics_at_risk + impact.hospitals_at_risk} health facilities, {impact.markets_at_risk} markets

READER: {ROLE_DESCRIPTIONS[role]}, living or working near the {basin.river}. Write in English.
RULES:
1. TITLE — max 10 words, specific to this river and moment, not a generic label.
2. BODY — 3–5 short sentences. Lead with the single most important fact. Give the danger window primarily as a concrete number of days from today ("within 2 days", "over the next 3 days"), not vague soon-language; you may add the weekday in brackets, but the day-count is the main phrasing (numbers stay accurate in every translation, weekday names often do not). Translate one or two numbers into meaning a non-expert feels (e.g. "the river is already carrying twice its normal water"). Never dump all the statistics. No jargon, no panic, no exclamation marks, no emoji.
3. ACTIONS — 3 to 5, ordered by urgency. Each starts with a verb, is doable within 24–48 hours with local resources, and is tailored to the reader's role (a farmer moves grain and livestock; an officer pre-positions boats and alerts clinics). At most ONE information-type action. Banned phrases: "stay informed", "be prepared", "monitor the situation", "stay tuned", "remain vigilant".
4. Tone must match risk. If the trend is FALLING or the risk is easing, say so honestly.

Format your response EXACTLY as:
TITLE: [title]
BODY: [body paragraph]
ACTIONS:
- [action 1]
- [action 2]
- [action 3]
"""


def _river_behaviour(features: dict) -> str:
    lines = []
    if features.get("discharge_current"):
        lines.append(f"- River flow now: {features['discharge_current']:.0f} m³/s")
    if features.get("discharge_flood_ratio"):
        lines.append(f"- Water is at {features['discharge_flood_ratio'] * 100:.0f}% of the level that floods the plain")
    if features.get("discharge_anomaly"):
        lines.append(f"- Flow vs normal for this time of year: {features['discharge_anomaly']:.1f}× the historical median")
    if features.get("discharge_trend_3d") is not None:
        trend = features["discharge_trend_3d"]
        direction = "RISING" if trend > 0 else ("FALLING" if trend < 0 else "STEADY")
        lines.append(f"- 3-day trend: {direction} ({trend:+.0f} m³/s per day)")
    if features.get("discharge_forecast_max"):
        lines.append(f"- Highest forecast flow in next 7 days: {features['discharge_forecast_max']:.0f} m³/s")
    return "\n".join(lines) if lines else "- (no gauge detail available)"


def sms_text(advisory: Advisory, max_actions: Optional[int] = None) -> str:
    steps = "\n".join(f"• {action}" for action in advisory.actions[:max_actions])
    return f"{advisory.title}\n\n{advisory.body}\n\n{steps}"
