"""
Risk-rise notifications over Web Push.

Every maintenance round, each subscription's places are checked against the
level last seen for them. A rise to MODERATE or above sends one notification;
a fall is recorded silently, so the next rise notifies again. A browser that
has gone away (HTTP 404/410 from its push service) is forgotten.

No account and no email are involved: the browser's push service delivers it.
"""

import asyncio
import json
import logging
from urllib.parse import urlencode

from sqlalchemy import delete, select

from app.config import settings
from app.db import SessionLocal
from app.models.db_models import PushSubscriptionORM, SavedPlaceORM
from app.services.place_status import LEVEL_RANK, place_id, status_for

logger = logging.getLogger(__name__)

LEVEL_WORDS = {"MODERATE": "moderate", "HIGH": "high", "EXTREME": "extreme"}


def enabled() -> bool:
    return bool(settings.vapid_public_key and settings.vapid_private_key)


def _send_sync(sub: PushSubscriptionORM, payload: dict) -> int:
    """Send one push. Returns the push service's HTTP status (0 on a network error)."""
    from pywebpush import WebPushException, webpush

    try:
        resp = webpush(
            subscription_info={"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}},
            data=json.dumps(payload),
            vapid_private_key=settings.vapid_private_key,
            vapid_claims={"sub": settings.vapid_subject},
            ttl=6 * 3600,
            timeout=15,
        )
        return getattr(resp, "status_code", 201)
    except WebPushException as e:
        return getattr(e.response, "status_code", 0) if e.response is not None else 0
    except Exception:  # noqa: BLE001
        return 0


async def _places_for(session, sub: PushSubscriptionORM) -> list[dict]:
    if sub.user_id:
        rows = (await session.scalars(
            select(SavedPlaceORM).where(SavedPlaceORM.user_id == sub.user_id).limit(25)
        )).all()
        return [
            {"latitude": r.latitude, "longitude": r.longitude, "name": r.name,
             "country": r.country, "country_code": r.country_code}
            for r in rows
        ]
    try:
        return json.loads(sub.places or "[]")[:25]
    except ValueError:
        return []


async def check_all() -> int:
    """Check every subscription; return the number of notifications sent."""
    if not enabled():
        return 0
    sent = 0
    async with SessionLocal() as session:
        subs = (await session.scalars(select(PushSubscriptionORM))).all()
        for sub in subs:
            places = await _places_for(session, sub)
            try:
                seen = json.loads(sub.levels or "{}")
            except ValueError:
                seen = {}
            changed = False
            for place in places:
                status = await status_for(place, assess_missing=False)
                if not status:
                    continue
                pid = place_id(place["latitude"], place["longitude"])
                level = status["level"]
                before = seen.get(pid)
                seen[pid] = level
                changed = changed or before != level
                rose = before is not None and LEVEL_RANK.get(level, 0) > LEVEL_RANK.get(before, 0)
                if not rose or LEVEL_RANK.get(level, 0) < LEVEL_RANK["MODERATE"]:
                    continue
                name = place.get("name") or "A saved place"
                payload = {
                    "title": f"{name}: risk now {LEVEL_WORDS.get(level, level.lower())}",
                    "body": status.get("headline") or f"{status.get('top_label') or 'A hazard'} has risen.",
                    "url": "/?" + urlencode({
                        "lat": place["latitude"], "lon": place["longitude"], "name": name,
                        **({"country": place["country"]} if place.get("country") else {}),
                        **({"country_code": place["country_code"]} if place.get("country_code") else {}),
                    }),
                    "tag": f"tayari-{pid}",
                }
                code = await asyncio.to_thread(_send_sync, sub, payload)
                if code in (404, 410):
                    await session.execute(delete(PushSubscriptionORM).where(PushSubscriptionORM.endpoint == sub.endpoint))
                    changed = False
                    break
                if 200 <= code < 300:
                    sent += 1
                else:
                    sub.failures = (sub.failures or 0) + 1
            if changed:
                sub.levels = json.dumps(seen)
        await session.commit()
    if sent:
        logger.info(f"Push: sent {sent} risk-rise notifications")
    return sent


async def guest_places() -> list[dict]:
    """Places guests asked to be notified about, so maintenance keeps them fresh."""
    out: list[dict] = []
    async with SessionLocal() as session:
        for raw in (await session.scalars(
            select(PushSubscriptionORM.places).where(PushSubscriptionORM.user_id.is_(None))
        )).all():
            try:
                out.extend(json.loads(raw or "[]")[:25])
            except ValueError:
                continue
    return out
