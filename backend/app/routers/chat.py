"""Questions about the flood advice for a basin."""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.advice import llm
from app.advice.languages import LANGUAGE_NAMES
from app.advice.readers import ROLE_DESCRIPTIONS
from app.basins.assessment import assess, fetch_river_and_rain, flow_today, latest_flow
from app.config import settings
from app.db import get_session
from app.limiter import limiter
from app.models.db_models import ChatMemoryORM, UserProfileORM
from app.models.schemas import (
    BasinConfig, ChatRequest, ChatResponse, DailyDischarge, FloodRiskScore, ImpactAssessment,
    Language, UserRole,
)
from app.routers.shared import basin_or_404
from app.services.auth import get_optional_user

logger = logging.getLogger(__name__)
router = APIRouter()

MAX_QUESTIONS = 5
MEMORY_TURNS = 10


@router.post("/chat/{basin_id}", response_model=ChatResponse)
@limiter.limit("10/minute")
async def chat_advisory(
    request: Request,
    basin_id: str,
    chat_req: ChatRequest,
    session: AsyncSession = Depends(get_session),
    user: Optional[UserProfileORM] = Depends(get_optional_user),
):
    """
    Follow-up chat about a flood advisory.
    Max 5 user messages per session.
    """
    if not settings.groq_api_key:
        return ChatResponse(
            reply="The chat feature requires a Groq API key to be configured.",
            messages_remaining=0,
        )
    questions = sum(1 for m in chat_req.session_messages if m.get("role") == "user") + 1
    if questions > MAX_QUESTIONS:
        raise HTTPException(status_code=429, detail="Maximum 5 questions per session reached.")

    basin = basin_or_404(basin_id)
    try:
        river, rain = await fetch_river_and_rain(basin)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Data fetch error: {str(e)} ({type(e).__name__})")
    risk, impact = assess(basin, river, rain)

    # Memory belongs to whoever is signed in, never to an id in the request.
    user_id = user.id if user else None
    messages = [
        {"role": "system", "content": _system_prompt(
            basin, river, risk, impact, chat_req.role, chat_req.language
        )},
        *(await _remembered(session, user_id, basin_id) if user_id else []),
        *(_as_turn(message) for message in chat_req.session_messages),
        {"role": "user", "content": chat_req.message},
    ]
    try:
        reply = await llm.complete(messages, max_tokens=512, temperature=0.6)
    except Exception as e:  # noqa: BLE001
        logger.error(f"Groq API error during chat: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate chat response.")

    if user_id:
        await _remember(session, user_id, basin_id, chat_req.message, reply)
    return ChatResponse(reply=reply, messages_remaining=MAX_QUESTIONS - questions)


def _as_turn(message: dict) -> dict:
    """The apps call the assistant "ai"."""
    role = message.get("role", "user")
    return {"role": "assistant" if role == "ai" else role, "content": message.get("content", "")}


def _system_prompt(
    basin: BasinConfig, river: list[DailyDischarge], risk: FloodRiskScore,
    impact: ImpactAssessment, role: UserRole, language: Language,
) -> str:
    flow = flow_today(river) or latest_flow(river) or 0.0
    highest = max((day.discharge_mean or 0.0 for day in river), default=0.0)
    return f"""
You are the Tayari flood advisor for {basin.name}.
Answer the user's follow-up question about the flood advisory.
Stay factual, cite the data you were given, and keep answers under 150 words.
Write plain sentences: no emoji.
Write entirely in {LANGUAGE_NAMES[language]}.

CONTEXT:
Risk Level: {risk.risk_level.value}
River: {basin.river}
Current Flow: {flow:.1f} m³/s
Max Forecast Flow: {highest:.1f} m³/s

Impact:
Population at risk: {impact.estimated_population_at_risk}
Schools: {impact.schools_at_risk}
Clinics: {impact.clinics_at_risk}

User Role: {ROLE_DESCRIPTIONS[role]}
""".strip()


# Memory makes an answer better but is not needed for one, so a database problem is only logged.

async def _remembered(session: AsyncSession, user_id: str, basin_id: str) -> list[dict]:
    """What was said about this basin before, oldest first."""
    try:
        newest_first = (await session.scalars(
            select(ChatMemoryORM)
            .where(ChatMemoryORM.user_id == user_id)
            .where(ChatMemoryORM.basin_id == basin_id)
            .order_by(ChatMemoryORM.created_at.desc())
            .limit(MEMORY_TURNS)
        )).all()
        return [{"role": turn.role, "content": turn.content} for turn in reversed(newest_first)]
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Chat memory lookup failed ({e}); continuing without it")
        return []


async def _remember(
    session: AsyncSession, user_id: str, basin_id: str, question: str, answer: str,
) -> None:
    try:
        for role, content in (("user", question), ("assistant", answer)):
            session.add(ChatMemoryORM(
                user_id=user_id, basin_id=basin_id, role=role, content=content
            ))
        await session.commit()
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Chat memory write failed ({e}); ignoring")
        await session.rollback()
