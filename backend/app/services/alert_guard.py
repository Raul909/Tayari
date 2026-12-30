"""
Stops the same warning from going out twice.

Two rules. One phone gets at most one alert in five minutes: that is counted in memory, so it
holds even when the database is down. One subject, a basin or a hazard at a place, is sent at
most once in twelve hours: the alert history in the database knows that.
"""

import asyncio
import logging
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import SessionLocal, as_utc
from app.models.db_models import AlertORM
from app.models.hazards import HazardAlertRequest
from app.models.schemas import AlertRequest, RiskLevel

logger = logging.getLogger(__name__)

PHONE_COOLDOWN_SECONDS = 300
REPEAT_AFTER = timedelta(hours=12)

# The risk level of an alert that is being sent. The history does not show those.
_PENDING = "PENDING"

_last_sent: dict[str, float] = {}
# Two requests for one subject take turns, or both would find that nothing was sent yet.
_locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)


class Earlier(Enum):
    """The alert that is already there."""

    BEING_SENT = "being sent"
    SENT = "sent"


class AlreadyAlerted(Exception):
    def __init__(self, earlier: Earlier):
        super().__init__(earlier.value)
        self.earlier = earlier


def cooldown_message(phone_numbers: list[str]) -> Optional[str]:
    """What to say if any of these phones just got an alert, or None if all may get one."""
    now = time.time()
    waiting = [p for p in phone_numbers if now - _last_sent.get(p, 0) < PHONE_COOLDOWN_SECONDS]
    if not waiting:
        return None
    minutes = int((PHONE_COOLDOWN_SECONDS - (now - _last_sent[waiting[0]])) / 60) + 1
    return (
        f"Rate limit: {', '.join(waiting)} received an alert recently. "
        f"Please wait ~{minutes} min before sending again."
    )


def start_cooldown(phone_numbers: list[str]) -> None:
    now = time.time()
    for phone in phone_numbers:
        _last_sent[phone] = now


async def reserve(
    session: Optional[AsyncSession], subject: str, request: AlertRequest | HazardAlertRequest,
) -> int:
    """
    Claims the right to alert about this subject, and returns the id of the alert's record.

    Raises AlreadyAlerted if there is an earlier alert, and a database error if it cannot tell.
    """
    if session is None:
        raise ConnectionError("no database session")
    async with _locks[subject]:
        earlier = await _earlier_alert(session, subject)
        if earlier is not None:
            raise AlreadyAlerted(earlier)
        start_cooldown(request.phone_numbers)
        record = AlertORM(
            basin_id=subject,
            risk_level=_PENDING,
            role=request.role.value,
            language=request.language.value,
            recipients_count=len(request.phone_numbers),
            advisory_text="",
        )
        session.add(record)
        await session.commit()
        await session.refresh(record)
        return record.id


async def _earlier_alert(session: AsyncSession, subject: str) -> Optional[Earlier]:
    alert = await session.scalar(
        select(AlertORM)
        .where(
            AlertORM.basin_id == subject,
            AlertORM.risk_level.in_([RiskLevel.HIGH.value, RiskLevel.EXTREME.value, _PENDING]),
        )
        .order_by(AlertORM.id.desc())
        .limit(1)
    )
    if alert is None:
        return None
    if alert.risk_level == _PENDING:
        return Earlier.BEING_SENT
    if datetime.now(timezone.utc) - as_utc(alert.sent_at) < REPEAT_AFTER:
        return Earlier.SENT
    return None


async def record(alert_id: Optional[int], risk_level: RiskLevel, text: str) -> None:
    """The alert went out: put it in the history."""
    if alert_id is None:
        return
    async with SessionLocal() as session:
        alert = await session.get(AlertORM, alert_id)
        if alert is not None:
            alert.risk_level = risk_level.value
            alert.advisory_text = text
            await session.commit()


async def release(alert_id: Optional[int]) -> None:
    """The alert did not go out: let the next request for it through."""
    if alert_id is None:
        return
    try:
        async with SessionLocal() as session:
            alert = await session.get(AlertORM, alert_id)
            if alert is not None and alert.risk_level == _PENDING:
                await session.delete(alert)
                await session.commit()
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Could not clear the reservation for alert #{alert_id}: {e}")
