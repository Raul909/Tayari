"""
Questions about the hazards at a place.

Everyone gets an answer. Someone who is signed in is also remembered between visits. A guest's
app keeps the conversation itself, and hands it over when they make an account.
"""

import asyncio
import logging
from typing import Optional

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.advice import llm
from app.config import settings
from app.db import get_session
from app.limiter import limiter
from app.models.db_models import ChatMemoryORM, UserProfileORM
from app.models.hazards import HazardType, LocationHazardProfile, LocationRef
from app.models.schemas import Language, UserRole
from app.services import assistant, profiles
from app.services.auth import get_current_user, get_optional_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/assistant", tags=["Assistant"])

# After this long a plain summary is a better answer than more waiting.
_MODEL_TIMEOUT_SECONDS = 25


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


def _known(options: type, value: str, default):
    """The language or role an account has stored, unless Tayari no longer offers it."""
    try:
        return options(value)
    except ValueError:
        return default


def _context(latitude: float, longitude: float) -> str:
    """What a remembered message was about. Stored, so keep its form."""
    return f"loc:{latitude:.2f},{longitude:.2f}"


async def _profile(body: AssistantRequest) -> Optional[LocationHazardProfile]:
    place = LocationRef(
        latitude=body.latitude, longitude=body.longitude, name=body.place_name,
        country=body.country, country_code=body.country_code,
    )
    try:
        return LocationHazardProfile.model_validate_json(await profiles.current_profile(place))
    except Exception as e:  # noqa: BLE001
        key = profiles.profile_key(place)
        logger.warning(f"Assistant could not assess {key}: {type(e).__name__}: {e}")
        return None


@router.post("")
@limiter.limit("12/minute;120/hour")
async def ask(
    request: Request,
    body: AssistantRequest,
    session: AsyncSession = Depends(get_session),
    user: Optional[UserProfileORM] = Depends(get_optional_user),
):
    language = body.language or Language.ENGLISH
    role = body.role or UserRole.GENERAL
    if user is not None:
        language = body.language or _known(Language, user.preferred_language, language)
        role = body.role or _known(UserRole, user.preferred_role, role)
    place = body.place_name or f"{body.latitude:.3f}, {body.longitude:.3f}"
    profile = await _profile(body)

    memory, followed = [], []
    if user is not None:
        try:
            memory = await assistant.recall(session, user.id)
            followed = await assistant.followed_places(session, user.id)
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Assistant memory lookup failed ({e}); answering without it")
            await session.rollback()

    reply = None
    if settings.groq_api_key and profile is not None:
        personal = assistant.about_the_person(user.display_name, followed) if user else ""
        messages = [
            {"role": "system", "content": assistant.system_prompt(
                place, body.country, profile, body.hazard, role, language, personal
            )},
            *({"role": turn.role, "content": turn.content} for turn in [*memory, *body.session_messages]),
            {"role": "user", "content": body.message},
        ]
        try:
            reply = await asyncio.wait_for(
                llm.complete(messages, max_tokens=420, temperature=0.4),
                timeout=_MODEL_TIMEOUT_SECONDS,
            )
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Assistant model call failed: {type(e).__name__}: {e}")

    answer = reply or assistant.plain_answer(place, profile)
    remembered = user is not None and await assistant.remember(
        session, user, _context(body.latitude, body.longitude), body.message, answer
    )
    return {
        "reply": answer,
        "generated_by": "ai" if reply else "summary",
        "remembered": remembered,
        "assessed_at": profile.generated_at.isoformat() if profile else None,
    }


@router.get("/memory")
async def get_memory(
    user: UserProfileORM = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """The signed-in user's recent conversation, oldest first."""
    return [
        {
            "role": turn.role,
            "content": turn.content,
            "context": turn.basin_id,
            "created_at": turn.created_at.isoformat() if turn.created_at else None,
        }
        for turn in await assistant.recall(session, user.id, limit=60)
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
    has_place = body.latitude is not None and body.longitude is not None
    context = _context(body.latitude, body.longitude) if has_place else "guest"
    for turn in body.messages:
        session.add(ChatMemoryORM(
            user_id=user.id, basin_id=context, role=turn.role, content=turn.content
        ))
    await session.commit()
    return {"imported": len(body.messages)}
