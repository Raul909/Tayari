"""
Alert API router.

Sent-alert history is persisted to the shared database so it survives restarts
and is visible to both the web dashboard and the mobile app.
"""

import asyncio
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import (
    APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.limiter import limiter

from app.db import get_optional_session, get_session
from app.models.db_models import AlertORM, UserProfileORM
from app.models.hazards import HazardAlertRequest, alert_subject
from app.models.schemas import (
    AlertRecord, AlertRequest, AlertResponse, RiskLevel,
)
from app.services.advisory import generate_advisory
from app.services.alerts import send_sms_alert
from app.services.auth import get_optional_user
from app.services.flood_data import fetch_river_discharge
from app.services.flood_model import compute_flood_risk
from app.services.impact import compute_impact
from app.services.weather_data import fetch_upstream_rainfall

import json
import time

logger = logging.getLogger(__name__)
router = APIRouter()

# In-memory tracking of phone number dispatches with timestamp to prevent duplicate alerting
_phone_send_history: dict[str, float] = {}
PHONE_COOLDOWN_SECONDS = 300  # 5 minutes cooldown per phone number


_basins_path = Path(__file__).parent.parent / "data" / "basins.json"

# One lock per basin serializes concurrent /alerts/send calls for that basin so
# the 12-hour dedup check-then-act below can't race two simultaneous requests
# into both queuing (and paying for) a duplicate Twilio SMS blast.
_alert_locks: dict[str, asyncio.Lock] = {}


def _get_alert_lock(basin_id: str) -> asyncio.Lock:
    lock = _alert_locks.get(basin_id)
    if lock is None:
        lock = _alert_locks[basin_id] = asyncio.Lock()
    return lock


# Risk levels a sent AlertORM row can carry once fully processed — used to
# filter out in-flight "PENDING" reservation rows from the public history feed.
_TERMINAL_RISK_LEVELS = [r.value for r in RiskLevel]


def _get_basin_config(basin_id: str):
    from app.models.schemas import BasinConfig
    with open(_basins_path) as f:
        data = json.load(f)
    for b in data["basins"]:
        if b["id"] == basin_id:
            return BasinConfig(**b)
    raise HTTPException(status_code=404, detail=f"Basin '{basin_id}' not found")


# ─── Alert Endpoints ─────────────────────────────────────────────────────────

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
    # 1. Per-phone rate limit check
    now = time.time()
    rate_limited_phones = []
    valid_phones = []
    for phone in alert_req.phone_numbers:
        last_sent = _phone_send_history.get(phone, 0)
        if (now - last_sent) < PHONE_COOLDOWN_SECONDS:
            rate_limited_phones.append(phone)
        else:
            valid_phones.append(phone)

    if rate_limited_phones:
        mins_remaining = int((PHONE_COOLDOWN_SECONDS - (now - _phone_send_history[rate_limited_phones[0]])) / 60) + 1
        return AlertResponse(
            success=False,
            message=f"Rate limit: {', '.join(rate_limited_phones)} received an alert recently. Please wait ~{mins_remaining} min before sending again.",
            sms_count=0,
        )

    basin = _get_basin_config(alert_req.basin_id)

    # 2. Reserve dedup slot for basin
    async with _get_alert_lock(alert_req.basin_id):
        stmt = select(AlertORM).where(
            AlertORM.basin_id == alert_req.basin_id,
            # HIGH/EXTREME = a completed send; PENDING = one currently in flight.
            AlertORM.risk_level.in_(["HIGH", "EXTREME", "PENDING"]),
        ).order_by(AlertORM.id.desc()).limit(1)

        recent_alert = (await session.scalars(stmt)).first()
        if recent_alert:
            if recent_alert.risk_level == "PENDING":
                return AlertResponse(
                    success=True,
                    message="Alert skipped: a send for this basin is already in progress.",
                    sms_count=0,
                )
            time_since = datetime.now(recent_alert.sent_at.tzinfo) - recent_alert.sent_at
            if time_since.total_seconds() < 12 * 3600:
                return AlertResponse(
                    success=True,
                    message="Alert skipped: An alert was already sent for this basin within the last 12 hours.",
                    sms_count=0
                )

        # Record phone timestamps
        for phone in valid_phones:
            _phone_send_history[phone] = now

        # Reserve the dedup slot synchronously, before queuing the background
        # task, so a concurrent request sees it immediately (see PENDING check above).
        pending = AlertORM(
            basin_id=alert_req.basin_id,
            risk_level="PENDING",
            role=alert_req.role.value,
            language=alert_req.language.value,
            recipients_count=len(alert_req.phone_numbers),
            advisory_text="",
        )
        session.add(pending)
        await session.commit()
        await session.refresh(pending)

    background_tasks.add_task(
        _process_and_send_alert,
        request=alert_req,
        basin=basin,
        alert_row_id=pending.id,
    )

    return AlertResponse(
        success=True,
        message="Alert processing queued successfully.",
        sms_count=len(alert_req.phone_numbers)
    )

async def _process_and_send_alert(request: AlertRequest, basin, alert_row_id: int):
    """Background task to generate advisory and send SMS."""
    # We need a new DB session since this runs in the background
    from app.db import SessionLocal

    try:
        # Generate the advisory — fetch both data feeds concurrently
        discharge_data, rainfall_data = await asyncio.gather(
            fetch_river_discharge(
                basin.gauge_point.latitude,
                basin.gauge_point.longitude,
                forecast_days=3,
                past_days=7,
            ),
            fetch_upstream_rainfall(
                basin.upstream_point.latitude,
                basin.upstream_point.longitude,
                forecast_days=3,
                past_days=7,
            ),
        )

        risk = compute_flood_risk(basin, discharge_data, rainfall_data)
        impact = compute_impact(request.basin_id, risk.risk_level)

        advisory = await generate_advisory(
            risk=risk,
            impact=impact,
            basin_name=basin.name,
            river_name=basin.river,
            country=basin.country,
            role=request.role,
            language=request.language,
        )

        # Format SMS text
        sms_text = f"{advisory.title}\n\n{advisory.body}\n\n"
        sms_text += "\n".join(f"• {a}" for a in advisory.actions[:3])  # Max 3 actions for SMS

        # Deliver via Twilio (or simulate if Twilio isn't configured)
        await send_sms_alert(sms_text, request.phone_numbers)

        # Resolve the PENDING reservation into the completed alert record.
        async with SessionLocal() as session:
            row = await session.get(AlertORM, alert_row_id)
            if row is not None:
                row.risk_level = risk.risk_level.value
                row.advisory_text = sms_text
                await session.commit()

    except Exception as e:
        logger.error(f"Failed to process background alert for {basin.id}: {e}")
        # Drop the PENDING reservation so a failed send doesn't permanently
        # block future alerts for this basin.
        async with SessionLocal() as session:
            row = await session.get(AlertORM, alert_row_id)
            if row is not None and row.risk_level == "PENDING":
                await session.delete(row)
                await session.commit()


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
    now = time.time()
    rate_limited = [
        p for p in alert_req.phone_numbers
        if (now - _phone_send_history.get(p, 0)) < PHONE_COOLDOWN_SECONDS
    ]
    if rate_limited:
        wait_min = int(
            (PHONE_COOLDOWN_SECONDS - (now - _phone_send_history[rate_limited[0]])) / 60
        ) + 1
        return AlertResponse(
            success=False,
            message=(
                f"Rate limit: {', '.join(rate_limited)} received an alert recently. "
                f"Please wait ~{wait_min} min before sending again."
            ),
            sms_count=0,
        )

    subject = alert_subject(alert_req.hazard, alert_req.latitude, alert_req.longitude)
    pending_id: Optional[int] = None
    degraded = session is None

    if session is not None:
        async with _get_alert_lock(subject):
            stmt = (
                select(AlertORM)
                .where(
                    AlertORM.basin_id == subject,
                    AlertORM.risk_level.in_(["HIGH", "EXTREME", "PENDING"]),
                )
                .order_by(AlertORM.id.desc())
                .limit(1)
            )
            try:
                recent = (await session.scalars(stmt)).first()
            except Exception as e:  # noqa: BLE001
                logger.warning(f"Duplicate check unavailable ({e}); sending anyway")
                recent, degraded = None, True

            if recent:
                if recent.risk_level == "PENDING":
                    return AlertResponse(
                        success=True,
                        message="Alert skipped: a send for this hazard and place is already in progress.",
                        sms_count=0,
                    )
                elapsed = datetime.now(recent.sent_at.tzinfo) - recent.sent_at
                if elapsed.total_seconds() < 12 * 3600:
                    return AlertResponse(
                        success=True,
                        message=(
                            "Alert skipped: an alert for this hazard and place was already "
                            "sent within the last 12 hours."
                        ),
                        sms_count=0,
                    )

            for phone in alert_req.phone_numbers:
                _phone_send_history[phone] = now

            if not degraded:
                try:
                    pending = AlertORM(
                        basin_id=subject,
                        risk_level="PENDING",
                        role=alert_req.role.value,
                        language=alert_req.language.value,
                        recipients_count=len(alert_req.phone_numbers),
                        advisory_text="",
                    )
                    session.add(pending)
                    await session.commit()
                    await session.refresh(pending)
                    pending_id = pending.id
                except Exception as e:  # noqa: BLE001
                    logger.warning(f"Could not reserve an alert record ({e}); sending anyway")
                    degraded = True
    else:
        for phone in alert_req.phone_numbers:
            _phone_send_history[phone] = now

    background_tasks.add_task(
        _process_and_send_hazard_alert, alert_req=alert_req, alert_row_id=pending_id
    )
    return AlertResponse(
        success=True,
        message=(
            "Alert queued. The database is unavailable, so this send is not recorded and "
            "the 12-hour duplicate guard is not active for it."
            if degraded
            else "Alert processing queued successfully."
        ),
        sms_count=len(alert_req.phone_numbers),
    )


async def _process_and_send_hazard_alert(
    alert_req: HazardAlertRequest, alert_row_id: Optional[int]
):
    """Assess the location, write the advisory, send it, and resolve the record."""
    from app.db import SessionLocal
    from app.hazards.advisory import generate_hazard_advisory, sms_text as build_sms
    from app.hazards.engine import assess_location
    from app.models.hazards import LocationRef

    try:
        place = LocationRef(
            latitude=alert_req.latitude,
            longitude=alert_req.longitude,
            name=alert_req.place_name,
        )
        profile = await assess_location(alert_req.latitude, alert_req.longitude, place=place)
        risk = next((r for r in profile.hazards if r.hazard == alert_req.hazard), None)
        if risk is None:
            raise ValueError(
                f"'{alert_req.hazard.value}' is not a relevant hazard at this location"
            )

        advisory = await generate_hazard_advisory(
            risk=risk, location=profile.location, role=alert_req.role, language=alert_req.language
        )
        text = build_sms(advisory)
        # Delivery first. Everything below is bookkeeping, and bookkeeping must
        # never be able to stop a warning that has already been written.
        await send_sms_alert(text, alert_req.phone_numbers)

        if alert_row_id is not None:
            try:
                async with SessionLocal() as session:
                    row = await session.get(AlertORM, alert_row_id)
                    if row is not None:
                        row.risk_level = risk.risk_level.value
                        row.advisory_text = text
                        await session.commit()
            except Exception as e:  # noqa: BLE001
                logger.warning(f"Alert #{alert_row_id} sent but not recorded: {e}")

    except Exception as e:  # noqa: BLE001
        logger.error(f"Failed to process hazard alert #{alert_row_id}: {e}")
        # Drop the reservation so a failed send does not block this subject for
        # the next twelve hours.
        if alert_row_id is not None:
            try:
                async with SessionLocal() as session:
                    row = await session.get(AlertORM, alert_row_id)
                    if row is not None and row.risk_level == "PENDING":
                        await session.delete(row)
                        await session.commit()
            except Exception:  # noqa: BLE001
                logger.warning(f"Could not clear the reservation for alert #{alert_row_id}")


@router.get("/alerts/history", response_model=list[AlertRecord])
async def get_alert_history(
    basin_id: str = Query(None, description="Filter by basin ID"),
    limit: int = Query(50, description="Max number of records"),
    session: AsyncSession = Depends(get_session),
):
    """Get the history of sent alerts (most recent last)."""
    from app.models.schemas import UserRole, Language

    stmt = select(AlertORM).where(AlertORM.risk_level.in_(_TERMINAL_RISK_LEVELS))
    if basin_id:
        stmt = stmt.where(AlertORM.basin_id == basin_id)
    stmt = stmt.order_by(AlertORM.id.desc()).limit(limit)

    rows = list(reversed((await session.scalars(stmt)).all()))
    return [
        AlertRecord(
            id=r.id,
            basin_id=r.basin_id,
            risk_level=RiskLevel(r.risk_level),
            role=UserRole(r.role),
            language=Language(r.language),
            recipients_count=r.recipients_count,
            sent_at=r.sent_at,
            advisory_text=r.advisory_text,
        )
        for r in rows
    ]
