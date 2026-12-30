"""Sending a warning by SMS, for a basin or for a hazard at any place, and the list of those sent."""

import logging
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_optional_session, get_session
from app.limiter import limiter
from app.models.db_models import AlertORM, UserProfileORM
from app.models.hazards import HazardAlertRequest, alert_subject
from app.models.schemas import (
    AlertRecord, AlertRequest, AlertResponse, Language, RiskLevel, UserRole,
)
from app.routers.shared import basin_or_404
from app.services import alert_guard
from app.services.alert_guard import AlreadyAlerted, Earlier
from app.services.alerts import deliver_basin_alert, deliver_hazard_alert
from app.services.auth import get_optional_user

logger = logging.getLogger(__name__)
router = APIRouter()

_BASIN_SKIPPED = {
    Earlier.BEING_SENT: "Alert skipped: a send for this basin is already in progress.",
    Earlier.SENT: (
        "Alert skipped: An alert was already sent for this basin within the last 12 hours."
    ),
}
_HAZARD_SKIPPED = {
    Earlier.BEING_SENT: (
        "Alert skipped: a send for this hazard and place is already in progress."
    ),
    Earlier.SENT: (
        "Alert skipped: an alert for this hazard and place was already sent within the last 12 hours."
    ),
}
_QUEUED = "Alert processing queued successfully."
_QUEUED_UNRECORDED = (
    "Alert queued. The database is unavailable, so this send is not recorded and "
    "the 12-hour duplicate guard is not active for it."
)


@router.post("/alerts/send", response_model=AlertResponse, status_code=202)
@limiter.limit("5/hour")
async def send_alert(
    request: Request,
    alert_req: AlertRequest,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    user: Optional[UserProfileORM] = Depends(get_optional_user),
):
    """
    Send an SMS alert for a basin (Load Balanced).

    Accessible to all users (guests and signed-in members).
    Enforces a 5-minute per-phone-number rate limit to prevent sending
    alerts to the same phone number repeatedly within a short window.
    """
    if wait := alert_guard.cooldown_message(alert_req.phone_numbers):
        return AlertResponse(success=False, message=wait)
    basin = basin_or_404(alert_req.basin_id)
    try:
        alert_id = await alert_guard.reserve(session, basin.id, alert_req)
    except AlreadyAlerted as e:
        return AlertResponse(success=True, message=_BASIN_SKIPPED[e.earlier])

    background_tasks.add_task(deliver_basin_alert, alert_req, basin, alert_id)
    return AlertResponse(success=True, message=_QUEUED, sms_count=len(alert_req.phone_numbers))


@router.post("/alerts/hazard/send", response_model=AlertResponse, status_code=202)
@limiter.limit("5/hour")
async def send_hazard_alert(
    request: Request,
    alert_req: HazardAlertRequest,
    background_tasks: BackgroundTasks,
    session: Optional[AsyncSession] = Depends(get_optional_session),
    user: Optional[UserProfileORM] = Depends(get_optional_user),
):
    """
    Send an SMS advisory for any hazard at any location.

    The basin endpoint above only ever worked for eight rivers. This one takes a
    hazard and a coordinate, so a heatwave warning for Seville and a landslide
    warning for a hillside in Nepal go out through the same path.

    Carries the same two protections: a five-minute per-phone cooldown so one
    number cannot be alerted repeatedly, and a twelve-hour duplicate guard per
    subject so a hazard is not re-sent to a community that already heard it.

    The warning still goes out when the database is down. The duplicate guard
    and the history record both live there, and both are worth having — but
    neither is worth withholding a warning over, and refusing to send one
    because an analytics store is paused is the wrong failure. The per-phone
    cooldown is in memory and keeps working regardless, so the worst case is a
    repeat after twelve hours rather than an unbounded resend.
    """
    if wait := alert_guard.cooldown_message(alert_req.phone_numbers):
        return AlertResponse(success=False, message=wait)
    subject = alert_subject(alert_req.hazard, alert_req.latitude, alert_req.longitude)
    try:
        alert_id = await alert_guard.reserve(session, subject, alert_req)
    except AlreadyAlerted as e:
        return AlertResponse(success=True, message=_HAZARD_SKIPPED[e.earlier])
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Could not check or record the alert ({e}); sending anyway")
        alert_guard.start_cooldown(alert_req.phone_numbers)
        alert_id = None

    background_tasks.add_task(deliver_hazard_alert, alert_req, alert_id)
    return AlertResponse(
        success=True,
        message=_QUEUED if alert_id is not None else _QUEUED_UNRECORDED,
        sms_count=len(alert_req.phone_numbers),
    )


@router.get("/alerts/history", response_model=list[AlertRecord])
async def get_alert_history(
    basin_id: str = Query(None, description="Filter by basin ID"),
    limit: int = Query(50, description="Max number of records"),
    session: AsyncSession = Depends(get_session),
):
    """Get the history of sent alerts (most recent last)."""
    query = select(AlertORM).where(AlertORM.risk_level.in_([level.value for level in RiskLevel]))
    if basin_id:
        query = query.where(AlertORM.basin_id == basin_id)
    newest_first = (await session.scalars(query.order_by(AlertORM.id.desc()).limit(limit))).all()
    return [
        AlertRecord(
            id=alert.id,
            basin_id=alert.basin_id,
            risk_level=RiskLevel(alert.risk_level),
            role=UserRole(alert.role),
            language=Language(alert.language),
            recipients_count=alert.recipients_count,
            sent_at=alert.sent_at,
            advisory_text=alert.advisory_text,
        )
        for alert in reversed(newest_first)
    ]
