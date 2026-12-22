"""
The orchestrator: location in, multi-hazard profile out.

Everything below this line is about ordering and honesty rather than physics.
The assessors decide what is true; this module decides what a person sees first,
which for a warning system is nearly as consequential. A page that lists nine
hazards alphabetically has technically told you about the flood arriving
tomorrow, and has functionally buried it.
"""

import logging
from datetime import datetime, timezone
from typing import Optional

from app.hazards import feeds
from app.hazards.assessors import ASSESSORS
from app.hazards.context import HazardContext, build_context
from app.hazards.registry import meta
from app.hazards.scoring import RISK_ORDER
from app.models.hazards import (
    HazardRisk,
    HazardType,
    LocationHazardProfile,
    LocationRef,
    Onset,
)
from app.models.schemas import Language, RiskLevel

logger = logging.getLogger(__name__)

# Hazards that arrive with no useful warning are promoted when they are live,
# because the reader's remaining decision time is measured in minutes.
URGENT_ONSETS = {Onset.INSTANT, Onset.MINUTES, Onset.HOURS}


def _sort_key(risk: HazardRisk) -> tuple:
    """
    Rank hazards by how urgently they need attention.

    Severity leads, but onset breaks near-ties: a landslide and a drought both
    scoring 0.4 are not equally urgent, because one of them can happen tonight.
    Susceptibility comes last so that among genuinely comparable cards the one
    this location is most exposed to sits higher.
    """
    urgency_bonus = 0.08 if (meta(risk.hazard).onset in URGENT_ONSETS and risk.score >= 0.25) else 0.0
    return (
        -RISK_ORDER[risk.risk_level],
        -(risk.score + urgency_bonus),
        -risk.susceptibility,
    )


async def assess_location(
    latitude: float,
    longitude: float,
    place: Optional[LocationRef] = None,
    ctx: Optional[HazardContext] = None,
) -> LocationHazardProfile:
    """
    Assess every hazard at a location and assemble the profile.

    An assessor raising is contained here rather than allowed to void the page:
    one hazard's bug costs its own card and is logged loudly, because the
    alternative — a blank screen during an emergency — is the worse failure by
    a wide margin.
    """
    if ctx is None:
        ctx = await build_context(latitude, longitude)

    risks: list[HazardRisk] = []
    screened_out: list[HazardType] = []

    for module in ASSESSORS:
        try:
            risk = module.assess(ctx)
        except Exception as e:  # noqa: BLE001
            logger.exception(f"Assessor '{module.hazard.value}' failed at ({latitude}, {longitude}): {e}")
            continue
        if risk is None:
            screened_out.append(module.hazard)
        else:
            risks.append(risk)

    risks.sort(key=_sort_key)

    overall = RiskLevel.LOW
    for risk in risks:
        if RISK_ORDER[risk.risk_level] > RISK_ORDER[overall]:
            overall = risk.risk_level

    top = risks[0] if risks else None
    headline = _profile_headline(risks, place)

    location = place or LocationRef(latitude=latitude, longitude=longitude)
    location.terrain = ctx.terrain

    return LocationHazardProfile(
        location=location,
        overall_risk=overall,
        top_hazard=top.hazard if top else None,
        headline=headline,
        hazards=risks,
        screened_out=screened_out,
        languages=_languages_for(location),
        generated_at=datetime.now(timezone.utc),
        partial=ctx.partial,
    )


def fill_from_previous(
    fresh: LocationHazardProfile, previous: LocationHazardProfile
) -> LocationHazardProfile:
    """
    Fill the gaps in a partial profile from the last complete one.

    When a feed is down its hazards drop out of the fresh profile entirely, so
    a place that normally shows eight hazards suddenly shows two — and reads as
    calmer than it is. Each missing hazard is put back from the last good
    assessment, marked `degraded` and labelled with that assessment's time, so
    the reader sees what was last known and how old it is. Hazards the fresh
    profile did score are always kept from the fresh profile.
    """
    have = {r.hazard for r in fresh.hazards}
    missing = set(fresh.screened_out)
    when = previous.generated_at.strftime("%d %b %H:%M UTC")
    restored = []
    for old in previous.hazards:
        if old.hazard in have or old.hazard not in missing:
            continue
        restored.append(old.model_copy(update={
            "degraded": True,
            "note": f"Live data is unavailable. This is the last assessment, from {when}.",
        }))
    if not restored:
        return fresh

    risks = sorted(fresh.hazards + restored, key=_sort_key)
    overall = RiskLevel.LOW
    for risk in risks:
        if RISK_ORDER[risk.risk_level] > RISK_ORDER[overall]:
            overall = risk.risk_level
    restored_types = {r.hazard for r in restored}
    return fresh.model_copy(update={
        "hazards": risks,
        "screened_out": [h for h in fresh.screened_out if h not in restored_types],
        "overall_risk": overall,
        "top_hazard": risks[0].hazard if risks else None,
        "headline": _profile_headline(risks, fresh.location),
    })


def _profile_headline(risks: list[HazardRisk], place: Optional[LocationRef]) -> str:
    """One line summarising the whole location."""
    where = (place.name if place and place.name else "this location")
    if not risks:
        return f"No hazards could be assessed for {where} right now."

    elevated = [r for r in risks if RISK_ORDER[r.risk_level] >= RISK_ORDER[RiskLevel.MODERATE]]
    if not elevated:
        return (
            f"Nothing elevated at {where}. {len(risks)} hazard"
            f"{'s are' if len(risks) != 1 else ' is'} being monitored here."
        )

    top = elevated[0]
    if len(elevated) == 1:
        return f"{top.label} is the active concern at {where} — {top.headline}"
    others = len(elevated) - 1
    return (
        f"{top.label} leads {others + 1} elevated hazards at {where} — {top.headline}"
    )


# The languages offered in each country, besides English, by ISO 3166 code.
# A language appears only where it is widely read: a Somali advisory is no help
# in Peru, and would push the English one down. Every language here passed the
# accuracy evaluation (docs/language-accuracy.md). Places not listed get English.
COUNTRY_LANGUAGES: dict[str, list[Language]] = {
    # East Africa and the Horn. Ethiopia is English only: Amharic and Oromo failed
    # the accuracy evaluation, and Afar was retired with them.
    "so": [Language.SOMALI, Language.ARABIC],
    "ke": [Language.SWAHILI],
    "tz": [Language.SWAHILI],
    "ug": [Language.SWAHILI],
    "cd": [Language.FRENCH, Language.SWAHILI],
    "rw": [Language.FRENCH, Language.SWAHILI],
    "bi": [Language.FRENCH, Language.SWAHILI],
    "dj": [Language.FRENCH, Language.ARABIC, Language.SOMALI],
    "er": [Language.ARABIC],
    "sd": [Language.ARABIC],
    "ss": [Language.ARABIC],
    "km": [Language.FRENCH, Language.ARABIC],
    # North Africa and the Arab states
    "eg": [Language.ARABIC],
    "sa": [Language.ARABIC],
    "ae": [Language.ARABIC],
    "ye": [Language.ARABIC],
    "iq": [Language.ARABIC],
    "jo": [Language.ARABIC],
    "ly": [Language.ARABIC],
    "sy": [Language.ARABIC],
    "om": [Language.ARABIC],
    "kw": [Language.ARABIC],
    "qa": [Language.ARABIC],
    "bh": [Language.ARABIC],
    "ps": [Language.ARABIC],
    "ma": [Language.ARABIC, Language.FRENCH],
    "dz": [Language.ARABIC, Language.FRENCH],
    "tn": [Language.ARABIC, Language.FRENCH],
    "lb": [Language.ARABIC, Language.FRENCH],
    "mr": [Language.ARABIC, Language.FRENCH],
    "td": [Language.FRENCH, Language.ARABIC],
    # South Asia
    "in": [Language.HINDI, Language.BENGALI, Language.TAMIL, Language.URDU],
    "bd": [Language.BENGALI],
    "pk": [Language.URDU],
    "np": [Language.NEPALI, Language.HINDI],
    "lk": [Language.TAMIL],
    "af": [Language.PASHTO, Language.PERSIAN],
    "ir": [Language.PERSIAN],
    # East and South-East Asia. Taiwan and Hong Kong write Traditional Chinese,
    # which Tayari does not produce; Burmese failed the evaluation.
    "cn": [Language.CHINESE],
    "sg": [Language.CHINESE, Language.TAMIL],
    "my": [Language.CHINESE, Language.TAMIL],
    "jp": [Language.JAPANESE],
    "id": [Language.INDONESIAN],
    "ph": [Language.FILIPINO],
    "vn": [Language.VIETNAMESE],
    "th": [Language.THAI],
    "tl": [Language.PORTUGUESE],
    # West Asia
    "tr": [Language.TURKISH],
    # The Americas
    "mx": [Language.SPANISH],
    "gt": [Language.SPANISH],
    "hn": [Language.SPANISH],
    "sv": [Language.SPANISH],
    "ni": [Language.SPANISH],
    "cr": [Language.SPANISH],
    "pa": [Language.SPANISH],
    "cu": [Language.SPANISH],
    "do": [Language.SPANISH],
    "pr": [Language.SPANISH],
    "co": [Language.SPANISH],
    "ve": [Language.SPANISH],
    "ec": [Language.SPANISH],
    "pe": [Language.SPANISH],
    "bo": [Language.SPANISH],
    "cl": [Language.SPANISH],
    "ar": [Language.SPANISH],
    "py": [Language.SPANISH],
    "uy": [Language.SPANISH],
    "us": [Language.SPANISH],
    "br": [Language.PORTUGUESE],
    "ht": [Language.HAITIAN_CREOLE, Language.FRENCH],
    "ca": [Language.FRENCH],
    "gf": [Language.FRENCH],
    "gp": [Language.FRENCH],
    "mq": [Language.FRENCH],
    # French- and Portuguese-speaking Africa, and Europe
    "sn": [Language.FRENCH],
    "ml": [Language.FRENCH],
    "bf": [Language.FRENCH],
    "ne": [Language.FRENCH],
    "ci": [Language.FRENCH],
    "gn": [Language.FRENCH],
    "bj": [Language.FRENCH],
    "tg": [Language.FRENCH],
    "cm": [Language.FRENCH],
    "ga": [Language.FRENCH],
    "cg": [Language.FRENCH],
    "cf": [Language.FRENCH],
    "mg": [Language.FRENCH],
    "re": [Language.FRENCH],
    "yt": [Language.FRENCH],
    "sc": [Language.FRENCH],
    "mz": [Language.PORTUGUESE],
    "ao": [Language.PORTUGUESE],
    "cv": [Language.PORTUGUESE],
    "gw": [Language.PORTUGUESE],
    "st": [Language.PORTUGUESE],
    "gq": [Language.SPANISH, Language.FRENCH, Language.PORTUGUESE],
    "es": [Language.SPANISH],
    "pt": [Language.PORTUGUESE],
    "fr": [Language.FRENCH],
    "be": [Language.FRENCH],
    "ch": [Language.FRENCH],
    "lu": [Language.FRENCH],
    "mc": [Language.FRENCH],
}


def _languages_for(location: LocationRef) -> list[Language]:
    """Advisory languages to offer for a location: English, then its own."""
    extras = COUNTRY_LANGUAGES.get((location.country_code or "").lower(), [])
    return [Language.ENGLISH] + [lang for lang in extras if lang != Language.ENGLISH]


async def global_events(min_magnitude: float = 4.5, days: int = 7) -> dict:
    """
    Live hazard events worldwide, for the map layer.

    Earthquakes come from USGS with a magnitude floor — below about M4.5 the map
    becomes a solid band along every plate boundary and stops communicating
    anything. Volcanic activity comes from the current weekly report.
    """
    from app.hazards import volcano_catalog

    quakes = await feeds.fetch_global_quakes(min_magnitude=min_magnitude, days=days)
    eruptions = await feeds.fetch_eruptions()

    active = []
    for eruption in eruptions or []:
        if not eruption.continuing:
            continue
        volcano = volcano_catalog.by_number(eruption.volcano_number)
        active.append(
            {
                "id": f"gvp-{eruption.volcano_number}",
                "hazard": HazardType.VOLCANO.value,
                "title": f"{eruption.volcano_name} — {eruption.label}",
                "name": eruption.volcano_name,
                "country": volcano.country if volcano else None,
                "latitude": eruption.latitude,
                "longitude": eruption.longitude,
                "status": eruption.label,
                "vei": eruption.vei,
                "url": volcano.url if volcano else "https://volcano.si.edu/",
            }
        )

    return {
        "earthquakes": [q.model_dump(mode="json") for q in quakes],
        "volcanoes": active,
        # Distinguishes "nothing is erupting" from "we could not find out",
        # so a client never renders an unread feed as an empty world.
        "unavailable": [] if eruptions is not None else ["volcanoes"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sources": [
            "USGS Earthquake Hazards Program",
            "Smithsonian Global Volcanism Program — eruption catalog",
        ],
    }
