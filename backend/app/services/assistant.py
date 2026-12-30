"""
What the assistant is told before it answers, and what people get when it cannot.

The model answers from the assessment of the place and nothing else. Someone who is signed in
is also remembered: their role, the places they follow, and what they said before.
"""

import logging
from typing import Optional

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.advice.languages import LANGUAGE_NAMES
from app.advice.readers import ROLE_DESCRIPTIONS
from app.models.db_models import ChatMemoryORM, SavedPlaceORM, UserProfileORM
from app.models.hazards import HazardType, LocationHazardProfile
from app.models.schemas import Language, UserRole
from app.services.place_status import saved_location, status_of

logger = logging.getLogger(__name__)

MEMORY_TURNS = 12  # earlier messages given to the model
MEMORY_KEEP = 200  # messages kept for each user
_FOLLOWED_PLACES = 8


def system_prompt(
    place: str,
    country: Optional[str],
    profile: LocationHazardProfile,
    asked_about: Optional[HazardType],
    role: UserRole,
    language: Language,
    personal: str,
) -> str:
    hazards = "\n".join(
        f"- {risk.label}: {risk.risk_level.value} (score {risk.score:.2f}). {risk.headline}"
        + (f" Lead time: {risk.lead_time}." if risk.lead_time else "")
        for risk in profile.hazards[:6]
    )
    focus = next((risk for risk in profile.hazards if risk.hazard == asked_about), None)
    return (
        f"You are Tayari's hazard assistant. You answer questions about natural hazards at {place}"
        f"{', ' + country if country else ''}.\n"
        "Use only the assessment below for facts about current conditions; say plainly when it"
        " does not cover something. Give concrete, practical steps. Keep answers under 160 words."
        " Plain sentences, no emoji, no markdown headings.\n"
        f"Write entirely in {LANGUAGE_NAMES[language]}.\n"
        f"Audience: {ROLE_DESCRIPTIONS[role]}.{personal}\n\n"
        f"ASSESSMENT at {profile.generated_at:%Y-%m-%d %H:%M} UTC — overall {profile.overall_risk.value}."
        f" {profile.headline}\n{hazards or '- No hazard is currently significant here.'}"
        + (f"\nThe question is about {focus.label}: {focus.summary}" if focus else "")
    )


def about_the_person(name: Optional[str], followed: list[str]) -> str:
    """The part of the prompt about someone who is signed in."""
    places = f" Places they follow, with their latest levels: {'; '.join(followed)}." if followed else ""
    return (
        f"\nThe person is signed in as {name or 'a Tayari user'}.{places}"
        "\nEarlier messages from them are included below as memory. Use what they"
        " told you before (household, livelihood, health needs, plans) to make the"
        " advice specific to them, without repeating it back."
    )


def plain_answer(place: str, profile: Optional[LocationHazardProfile]) -> str:
    """The assessment in a few sentences, for when the model does not answer."""
    if profile is None:
        return (
            f"I can't reach the hazard data for {place} right now, so I can't answer "
            "that properly. Please try again in a few minutes."
        )
    lines = [
        f"The assistant can't write a full answer right now, so here is the current picture for {place}."
    ]
    if profile.headline:
        lines.append(_sentence(profile.headline))
    for risk in profile.hazards[:3]:
        warning = f" Warning time: {_sentence(risk.lead_time)}" if risk.lead_time else ""
        lines.append(
            f"{risk.label}, {risk.risk_level.value.lower()} risk: {_sentence(risk.headline)}{warning}"
        )
    lines.append("Open a hazard above for what to do about it.")
    return "\n".join(lines)


def _sentence(text: str) -> str:
    text = text.strip()
    return text if not text or text[-1] in ".!?" else text + "."


async def followed_places(session: AsyncSession, user_id: str) -> list[str]:
    """
    "Beledweyne (moderate: extreme heat)" for each saved place. Only the name when no level is
    known: a question is no reason to assess them all.
    """
    rows = await session.scalars(
        select(SavedPlaceORM).where(SavedPlaceORM.user_id == user_id).limit(_FOLLOWED_PLACES)
    )
    described = []
    for row in rows.all():
        status = await status_of(saved_location(row), assess_missing=False)
        if status and status["top_label"]:
            described.append(f"{row.name} ({status['level'].lower()}: {status['top_label'].lower()})")
        else:
            described.append(row.name)
    return described


async def recall(session: AsyncSession, user_id: str, limit: int = MEMORY_TURNS) -> list[ChatMemoryORM]:
    """The latest messages, oldest first."""
    newest_first = await session.scalars(
        select(ChatMemoryORM)
        .where(ChatMemoryORM.user_id == user_id)
        .order_by(ChatMemoryORM.id.desc())
        .limit(limit)
    )
    return list(reversed(newest_first.all()))


async def remember(
    session: AsyncSession, user: UserProfileORM, context: str, question: str, answer: str,
) -> bool:
    """Keeps both messages and drops the oldest beyond MEMORY_KEEP. False when it could not."""
    try:
        for role, content in (("user", question), ("assistant", answer)):
            session.add(ChatMemoryORM(user_id=user.id, basin_id=context, role=role, content=content))
        await session.flush()
        too_old = (await session.scalars(
            select(ChatMemoryORM.id)
            .where(ChatMemoryORM.user_id == user.id)
            .order_by(ChatMemoryORM.id.desc())
            .offset(MEMORY_KEEP)
        )).all()
        if too_old:
            await session.execute(delete(ChatMemoryORM).where(ChatMemoryORM.id.in_(too_old)))
        await session.commit()
        return True
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Assistant memory write failed ({e})")
        await session.rollback()
        return False
