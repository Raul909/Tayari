"""
The assistant: questions about the hazards at a place, answered from that
place's live assessment.

Signed-in users get continuity. Their earlier questions and answers, the
places they follow and the role they gave (farmer, health worker, …) are
handed to the model, so a follow-up a week later starts from what they already
said instead of from nothing. Guests get the same answers without the memory;
their apps keep the conversation locally and hand it over on sign-up
(`POST /api/assistant/memory/import`).

Without a Groq key, or when the model is unreachable, the assistant still
answers — with a plain summary of the assessment rather than an error.
"""

import asyncio
import logging
from typing import Optional

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_session
from app.limiter import limiter
from app.models.db_models import ChatMemoryORM, SavedPlaceORM, UserProfileORM
from app.models.hazards import HazardType
from app.models.schemas import Language, UserRole
from app.services.advisory import LANGUAGE_NAMES, ROLE_DESCRIPTIONS
from app.services.auth import get_current_user, get_optional_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/assistant", tags=["Assistant"])

MEMORY_TURNS = 12        # earlier messages handed to the model
MEMORY_KEEP = 200        # messages kept per user before the oldest are dropped


class Turn(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(max_length=2000)


class AssistantRequest(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    place_name: Optional[str] = Field(default=None, max_length=160)
    country: Optional[str] = Field(default=None, max_length=80)
    country_code: Optional[str] = Field(default=None, max_length=2)
    hazard: Optional[HazardType] = None
    message: str = Field(min_length=1, max_length=600)
    language: Optional[Language] = None
    role: Optional[UserRole] = None
    session_messages: list[Turn] = Field(default_factory=list, max_length=20)


class MemoryImport(BaseModel):
    messages: list[Turn] = Field(max_length=20)
    latitude: Optional[float] = None
    longitude: Optional[float] = None


def _enum(cls, value, default):
    try:
        return cls(value)
    except ValueError:
        return default


def _context_key(lat: float, lon: float) -> str:
    return f"loc:{lat:.2f},{lon:.2f}"


async def _profile_for(body: "AssistantRequest"):
    """
    The same profile the page is showing, from the same cache: the assistant is
    almost always asked about a place the reader has just loaded, so this is
    usually a memory read rather than a fresh assessment.
    """
    from app.hazards.cache import coalesce
    from app.models.hazards import LocationHazardProfile
    from app.routers.hazards import _assess_to_json, _profile_cache

    cc = (body.country_code or "").lower()
    key = f"{body.latitude:.4f},{body.longitude:.4f}|{body.place_name or ''}|{body.country or ''}|{cc}"
    raw = _profile_cache.get(key)
    if raw is None:
        raw = await coalesce(
            f"profile:{key}",
            lambda: _assess_to_json(body.latitude, body.longitude, body.place_name, body.country, body.country_code, key),
        )
    return LocationHazardProfile.model_validate_json(raw)


async def _followed_with_status(places) -> list[str]:
    """
    "Beledweyne (moderate: extreme heat)" for each place the person follows,
    from the profile already in memory or the last stored one — no new
    assessments, so this costs reads, not upstream calls. Places with nothing
    stored yet are listed by name.
    """
    import json

    from app.routers.hazards import _profile_cache
    from app.services import snapshots

    out = []
    for p in places:
        key = f"{p.latitude:.4f},{p.longitude:.4f}|{p.name or ''}|{p.country or ''}|{(p.country_code or '').lower()}"
        raw = _profile_cache.get(key)
        if raw is None:
            stored = await snapshots.load(f"profile:{key}")
            raw = stored[0] if stored else None
        label = p.name
        if raw:
            try:
                prof = json.loads(raw)
                level = str(prof.get("overall_risk", "")).lower()
                top = (prof.get("hazards") or [{}])[0]
                if level and top.get("label"):
                    label = f"{p.name} ({level}: {str(top['label']).lower()})"
            except (ValueError, TypeError):
                pass
        out.append(label)
    return out


def _sentence(text: str) -> str:
    text = (text or "").strip()
    return text if not text or text[-1] in ".!?" else text + "."


def _summary_reply(profile, place: str) -> str:
    """What the assistant says when the model is not available."""
    if profile is None:
        return (
            f"I can't reach the hazard data for {place} right now, so I can't answer "
            "that properly. Please try again in a few minutes."
        )
    lines = [f"The assistant can't write a full answer right now, so here is the current picture for {place}."]
    if profile.headline:
        lines.append(_sentence(profile.headline))
    for r in profile.hazards[:3]:
        lead = f" Warning time: {_sentence(r.lead_time)}" if r.lead_time else ""
        lines.append(f"{r.label}, {r.risk_level.value.lower()} risk: {_sentence(r.headline)}{lead}")
    lines.append("Open a hazard above for what to do about it.")
    return "\n".join(lines)


@router.post("")
@limiter.limit("12/minute;120/hour")
async def ask(
    request: Request,
    body: AssistantRequest,
    session: AsyncSession = Depends(get_session),
    user: Optional[UserProfileORM] = Depends(get_optional_user),
):
    language = body.language or (_enum(Language, user.preferred_language, Language.ENGLISH) if user else Language.ENGLISH)
    role = body.role or (_enum(UserRole, user.preferred_role, UserRole.GENERAL) if user else UserRole.GENERAL)
    place = body.place_name or f"{body.latitude:.3f}, {body.longitude:.3f}"

    try:
        profile = await _profile_for(body)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Assistant could not assess {place}: {type(e).__name__}: {e}")
        profile = None

    memory: list[ChatMemoryORM] = []
    followed: list[str] = []
    if user is not None:
        try:
            memory = list(reversed((await session.scalars(
                select(ChatMemoryORM)
                .where(ChatMemoryORM.user_id == user.id)
                .order_by(ChatMemoryORM.id.desc())
                .limit(MEMORY_TURNS)
            )).all()))
            followed = await _followed_with_status(
                (await session.scalars(
                    select(SavedPlaceORM).where(SavedPlaceORM.user_id == user.id).limit(8)
                )).all()
            )
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Assistant memory lookup failed ({e}); answering without it")
            await session.rollback()

    reply: str
    generated_by = "summary"
    if settings.groq_api_key and profile is not None:
        focus = None
        if body.hazard:
            focus = next((r for r in profile.hazards if r.hazard == body.hazard), None)
        hazard_lines = "\n".join(
            f"- {r.label}: {r.risk_level.value} (score {r.score:.2f}). {r.headline}"
            + (f" Lead time: {r.lead_time}." if r.lead_time else "")
            for r in profile.hazards[:6]
        ) or "- No hazard is currently significant here."
        personal = ""
        if user is not None:
            personal = (
                f"\nThe person is signed in as {user.display_name or 'a Tayari user'}."
                + (f" Places they follow, with their latest levels: {'; '.join(followed)}." if followed else "")
                + "\nEarlier messages from them are included below as memory. Use what they"
                " told you before (household, livelihood, health needs, plans) to make the"
                " advice specific to them, without repeating it back."
            )
        system = (
            f"You are Tayari's hazard assistant. You answer questions about natural hazards at {place}"
            f"{', ' + body.country if body.country else ''}.\n"
            "Use only the assessment below for facts about current conditions; say plainly when it"
            " does not cover something. Give concrete, practical steps. Keep answers under 160 words."
            " Plain sentences, no emoji, no markdown headings.\n"
            f"Write entirely in {LANGUAGE_NAMES.get(language.value, language.value)}.\n"
            f"Audience: {ROLE_DESCRIPTIONS.get(role.value, 'a member of the public')}.{personal}\n\n"
            f"ASSESSMENT at {profile.generated_at:%Y-%m-%d %H:%M} UTC — overall {profile.overall_risk.value}."
            f" {profile.headline}\n{hazard_lines}"
            + (f"\nThe question is about {focus.label}: {focus.summary}" if focus else "")
        )
        messages = [{"role": "system", "content": system}]
        messages += [{"role": m.role, "content": m.content} for m in memory]
        messages += [{"role": t.role, "content": t.content} for t in body.session_messages]
        messages.append({"role": "user", "content": body.message})
        try:
            from app.services import llm

            reply = await asyncio.wait_for(asyncio.to_thread(
                llm.complete, llm.client(), messages, max_tokens=420, temperature=0.4,
            ), timeout=25)
            generated_by = "ai"
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Assistant model call failed: {type(e).__name__}: {e}")
            reply = _summary_reply(profile, place)
    else:
        reply = _summary_reply(profile, place)

    remembered = False
    if user is not None:
        try:
            ctx = _context_key(body.latitude, body.longitude)
            session.add(ChatMemoryORM(user_id=user.id, basin_id=ctx, role="user", content=body.message))
            session.add(ChatMemoryORM(user_id=user.id, basin_id=ctx, role="assistant", content=reply))
            await session.flush()
            # Keep the newest MEMORY_KEEP messages; the rest stop being useful
            # context long before they stop costing space.
            old_ids = (await session.scalars(
                select(ChatMemoryORM.id).where(ChatMemoryORM.user_id == user.id)
                .order_by(ChatMemoryORM.id.desc()).offset(MEMORY_KEEP)
            )).all()
            if old_ids:
                await session.execute(delete(ChatMemoryORM).where(ChatMemoryORM.id.in_(old_ids)))
            await session.commit()
            remembered = True
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Assistant memory write failed ({e})")
            await session.rollback()

    return {
        "reply": reply,
        "generated_by": generated_by,
        "remembered": remembered,
        "assessed_at": profile.generated_at.isoformat() if profile else None,
    }


@router.get("/memory")
async def get_memory(
    user: UserProfileORM = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """The signed-in user's recent conversation, oldest first."""
    rows = list(reversed((await session.scalars(
        select(ChatMemoryORM).where(ChatMemoryORM.user_id == user.id)
        .order_by(ChatMemoryORM.id.desc()).limit(60)
    )).all()))
    return [
        {"role": r.role, "content": r.content, "context": r.basin_id, "created_at": r.created_at.isoformat() if r.created_at else None}
        for r in rows
    ]


@router.delete("/memory", status_code=status.HTTP_204_NO_CONTENT)
async def clear_memory(
    user: UserProfileORM = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Forget everything the assistant remembers about this user."""
    await session.execute(delete(ChatMemoryORM).where(ChatMemoryORM.user_id == user.id))
    await session.commit()


@router.post("/memory/import", status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
async def import_memory(
    request: Request,
    body: MemoryImport,
    user: UserProfileORM = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Move a guest conversation into the account it just signed up for."""
    ctx = (
        _context_key(body.latitude, body.longitude)
        if body.latitude is not None and body.longitude is not None else "guest"
    )
    for turn in body.messages:
        session.add(ChatMemoryORM(user_id=user.id, basin_id=ctx, role=turn.role, content=turn.content))
    await session.commit()
    return {"imported": len(body.messages)}
