"""
Writes an alert and sends it by SMS. This runs after the request has been answered.

The risk is assessed again here, so the message says how things are now and not how they were
when somebody opened the page.
"""

import logging
from typing import Awaitable, Optional

from app.advice import basin_advisory, hazard_advisory
from app.basins.assessment import assess, fetch_river_and_rain
from app.hazards.engine import assess_location
from app.models.hazards import HazardAlertRequest, LocationRef
from app.models.schemas import AlertRequest, BasinConfig, RiskLevel
from app.services import alert_guard
from app.services.sms import send_sms_alert

logger = logging.getLogger(__name__)

# An SMS has room for only so many steps.
_MAX_ACTIONS = 3


async def deliver_basin_alert(
    request: AlertRequest, basin: BasinConfig, alert_id: Optional[int],
) -> None:
    writing = _write_basin_alert(request, basin)
    await _send(writing, request.phone_numbers, alert_id, release_unrecorded=True)


async def deliver_hazard_alert(request: HazardAlertRequest, alert_id: Optional[int]) -> None:
    writing = _write_hazard_alert(request)
    await _send(writing, request.phone_numbers, alert_id, release_unrecorded=False)


async def _send(
    writing: Awaitable[tuple[RiskLevel, str]], phone_numbers: list[str], alert_id: Optional[int],
    release_unrecorded: bool,
) -> None:
    """
    `release_unrecorded` is for a warning that went out but could not be put in the history:
    whether the next request for it is let through, and may repeat it.
    """
    try:
        risk_level, text = await writing
        await send_sms_alert(text, phone_numbers)
    except Exception as e:  # noqa: BLE001
        logger.error(f"Failed to process alert #{alert_id}: {e}")
        await alert_guard.release(alert_id)
        return
    # Only now, because nothing about the record may stop a warning that is ready.
    try:
        await alert_guard.record(alert_id, risk_level, text)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Alert #{alert_id} was sent but not recorded: {e}")
        if release_unrecorded:
            await alert_guard.release(alert_id)


async def _write_basin_alert(request: AlertRequest, basin: BasinConfig) -> tuple[RiskLevel, str]:
    risk, impact = assess(basin, *await fetch_river_and_rain(basin))
    advisory = await basin_advisory.generate_advisory(
        basin, risk, impact, request.role, request.language
    )
    return risk.risk_level, basin_advisory.sms_text(advisory, max_actions=_MAX_ACTIONS)


async def _write_hazard_alert(request: HazardAlertRequest) -> tuple[RiskLevel, str]:
    place = LocationRef(
        latitude=request.latitude, longitude=request.longitude, name=request.place_name
    )
    profile = await assess_location(request.latitude, request.longitude, place=place)
    risk = next((r for r in profile.hazards if r.hazard == request.hazard), None)
    if risk is None:
        raise ValueError(f"'{request.hazard.value}' is not a relevant hazard at this location")
    advisory = await hazard_advisory.generate_hazard_advisory(
        risk, profile.location, request.role, request.language
    )
    return risk.risk_level, hazard_advisory.sms_text(advisory)
