"""
Tells people when the risk rises at a place they follow. No account needed.

After every maintenance round, each browser and phone has its places compared with the levels
it was last told. A rise to MODERATE or above sends one alert. A fall is only noted, so that
the next rise counts again. A browser or phone that is gone is forgotten.
"""

import asyncio
import json
import logging
from typing import Awaitable, Callable, Optional
from urllib.parse import urlencode

from pywebpush import WebPushException, webpush
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import SessionLocal
from app.hazards.scoring import RISK_ORDER
from app.models.db_models import FcmTokenORM, PushSubscriptionORM, SavedPlaceORM
from app.models.hazards import LocationRef
from app.models.schemas import RiskLevel
from app.services import fcm
from app.services.place_status import MAX_PLACES, place_id, saved_location, status_of

logger = logging.getLogger(__name__)

# One browser, or one Android phone. Both tables have the same columns for places and levels.
Subscriber = PushSubscriptionORM | FcmTokenORM


def enabled() -> bool:
    return bool(settings.vapid_public_key and settings.vapid_private_key)


def follow(subscriber: Subscriber, user_id: Optional[str], places: list[dict]) -> None:
    """
    Set which places to watch. With an account, its saved places are watched instead.

    A guest's levels are forgotten for places no longer in the list, so that one added again
    later starts fresh.
    """
    listed = {place_id(place["latitude"], place["longitude"]) for place in places}
    seen = _decoded(subscriber.levels, {})
    subscriber.user_id = user_id
    subscriber.places = json.dumps(places)
    subscriber.levels = json.dumps(
        {place: level for place, level in seen.items() if user_id or place in listed}
    )


async def check_all() -> int:
    """Compares every subscriber's places. Returns how many alerts were sent."""
    async with SessionLocal() as session:
        sent = 0
        if enabled():
            sent += await _check(session, PushSubscriptionORM, _send_to_browser)
        if fcm.enabled():
            sent += await _check(session, FcmTokenORM, _send_to_phone)
        await session.commit()
    if sent:
        logger.info(f"Push: sent {sent} risk-rise notifications")
    return sent


async def guest_places() -> list[LocationRef]:
    """The places that people without an account asked to be alerted about."""
    places = []
    async with SessionLocal() as session:
        for table in (PushSubscriptionORM, FcmTokenORM):
            for stored in await session.scalars(select(table.places).where(table.user_id.is_(None))):
                places += _guest_places(stored)
    return places


def _decoded(text: Optional[str], default):
    try:
        return json.loads(text) if text else default
    except ValueError:
        return default


def _guest_places(stored: Optional[str]) -> list[LocationRef]:
    return [LocationRef(**place) for place in _decoded(stored, [])[:MAX_PLACES]]


async def _places_of(session: AsyncSession, subscriber: Subscriber) -> list[LocationRef]:
    if not subscriber.user_id:
        return _guest_places(subscriber.places)
    rows = await session.scalars(
        select(SavedPlaceORM).where(SavedPlaceORM.user_id == subscriber.user_id).limit(MAX_PLACES)
    )
    return [saved_location(row) for row in rows]


# Sends one alert and returns the HTTP status that came back, or 0 when nothing did.
Deliver = Callable[[Subscriber, dict], Awaitable[int]]


async def _check(session: AsyncSession, table: type[Subscriber], deliver: Deliver) -> int:
    sent = 0
    for subscriber in (await session.scalars(select(table))).all():
        alerts, gone = await _check_one(session, subscriber, deliver)
        sent += alerts
        if gone:
            await session.delete(subscriber)
    return sent


async def _check_one(
    session: AsyncSession, subscriber: Subscriber, deliver: Deliver,
) -> tuple[int, bool]:
    """How many alerts were sent, and whether the browser or phone is gone."""
    seen = _decoded(subscriber.levels, {})
    sent, changed = 0, False
    for place in await _places_of(session, subscriber):
        status = await status_of(place, assess_missing=False)
        if not status:
            continue
        key, level = place_id(place.latitude, place.longitude), status["level"]
        before, seen[key] = seen.get(key), level
        changed = changed or before != level
        if not _worth_an_alert(before, level):
            continue
        code = await deliver(subscriber, _alert(place, status))
        if code in (404, 410):
            return sent, True
        if 200 <= code < 300:
            sent += 1
        else:
            subscriber.failures = (subscriber.failures or 0) + 1
    if changed:
        subscriber.levels = json.dumps(seen)
    return sent, False


def _worth_an_alert(before: Optional[str], now: str) -> bool:
    rank = RISK_ORDER.get(now, 0)
    rose = before is not None and rank > RISK_ORDER.get(before, 0)
    return rose and rank >= RISK_ORDER[RiskLevel.MODERATE]


def _alert(place: LocationRef, status: dict) -> dict:
    name = place.name or "A saved place"
    query = {"lat": place.latitude, "lon": place.longitude, "name": name}
    if place.country:
        query["country"] = place.country
    if place.country_code:
        query["country_code"] = place.country_code
    return {
        "title": f"{name}: risk now {status['level'].lower()}",
        "body": status["headline"] or f"{status['top_label'] or 'A hazard'} has risen.",
        "url": "/?" + urlencode(query),
        "data": {key: str(value) for key, value in query.items()},
        "tag": f"tayari-{place_id(place.latitude, place.longitude)}",
    }


async def _send_to_browser(subscriber: PushSubscriptionORM, alert: dict) -> int:
    return await asyncio.to_thread(_web_push, subscriber, alert)


async def _send_to_phone(subscriber: FcmTokenORM, alert: dict) -> int:
    return await asyncio.to_thread(
        fcm.send, subscriber.token, alert["title"], alert["body"], alert["data"], alert["tag"]
    )


def _web_push(subscriber: PushSubscriptionORM, alert: dict) -> int:
    keys = {"p256dh": subscriber.p256dh, "auth": subscriber.auth}
    try:
        response = webpush(
            subscription_info={"endpoint": subscriber.endpoint, "keys": keys},
            data=json.dumps(alert),
            vapid_private_key=settings.vapid_private_key,
            vapid_claims={"sub": settings.vapid_subject},
            ttl=6 * 3600,
            timeout=15,
        )
    except WebPushException as e:
        return 0 if e.response is None else getattr(e.response, "status_code", 0)
    except Exception:  # noqa: BLE001
        return 0
    return getattr(response, "status_code", 201)
