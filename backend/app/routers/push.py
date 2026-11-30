"""
Saved-place status and risk-rise notifications (Web Push). No account needed.
"""

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_session
from app.limiter import limiter
from app.models.db_models import FcmTokenORM, PushSubscriptionORM, UserProfileORM
from app.services import push
from app.services.auth import get_optional_user
from app.services.place_status import place_id, statuses

router = APIRouter(prefix="/api", tags=["Places"])


class PlaceIn(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    name: Optional[str] = Field(default=None, max_length=160)
    country: Optional[str] = Field(default=None, max_length=80)
    country_code: Optional[str] = Field(default=None, max_length=2)


class StatusRequest(BaseModel):
    places: list[PlaceIn] = Field(max_length=25)


class PushKeys(BaseModel):
    p256dh: str = Field(max_length=200)
    auth: str = Field(max_length=100)


class PushSubscription(BaseModel):
    endpoint: str = Field(max_length=600, pattern=r"^https://")
    keys: PushKeys


class SubscribeRequest(BaseModel):
    subscription: PushSubscription
    places: list[PlaceIn] = Field(default_factory=list, max_length=25)


class UnsubscribeRequest(BaseModel):
    endpoint: str = Field(max_length=600)


@router.post("/places/status")
@limiter.limit("20/minute")
async def place_statuses(request: Request, body: StatusRequest):
    """The current level at each place (from stored assessments where possible)."""
    return await statuses([p.model_dump() for p in body.places])


@router.get("/push/key")
async def push_key():
    return {"enabled": push.enabled(), "public_key": settings.vapid_public_key if push.enabled() else None}


@router.post("/push/subscribe", status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
async def subscribe(
    request: Request,
    body: SubscribeRequest,
    session: AsyncSession = Depends(get_session),
    user: Optional[UserProfileORM] = Depends(get_optional_user),
):
    """
    Start (or update) notifications for this browser. Signed in, the account's
    saved places are used; as a guest, the places sent here.
    """
    if not push.enabled():
        raise HTTPException(status_code=503, detail="Notifications are not switched on yet.")
    sub = await session.get(PushSubscriptionORM, body.subscription.endpoint)
    places = [p.model_dump() for p in body.places]
    if sub is None:
        sub = PushSubscriptionORM(
            endpoint=body.subscription.endpoint,
            p256dh=body.subscription.keys.p256dh,
            auth=body.subscription.keys.auth,
            levels="{}",
            failures=0,
        )
        session.add(sub)
    sub.p256dh = body.subscription.keys.p256dh
    sub.auth = body.subscription.keys.auth
    sub.user_id = user.id if user else None
    sub.places = json.dumps(places)
    # Forget levels for places no longer followed, so a re-added place starts fresh.
    try:
        seen = json.loads(sub.levels or "{}")
    except ValueError:
        seen = {}
    keep = {place_id(p["latitude"], p["longitude"]) for p in places}
    sub.levels = json.dumps({k: v for k, v in seen.items() if user or k in keep})
    await session.commit()
    return {"subscribed": True, "places": len(places) if not user else None}


@router.post("/push/unsubscribe", status_code=status.HTTP_204_NO_CONTENT)
async def unsubscribe(body: UnsubscribeRequest, session: AsyncSession = Depends(get_session)):
    await session.execute(delete(PushSubscriptionORM).where(PushSubscriptionORM.endpoint == body.endpoint))
    await session.commit()


# ─── Android (Firebase Cloud Messaging) ──────────────────────────────────────


class FcmSubscribeRequest(BaseModel):
    token: str = Field(min_length=20, max_length=400)
    places: list[PlaceIn] = Field(default_factory=list, max_length=25)


class FcmUnsubscribeRequest(BaseModel):
    token: str = Field(max_length=400)


@router.post("/push/fcm/subscribe", status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
async def fcm_subscribe(
    request: Request,
    body: FcmSubscribeRequest,
    session: AsyncSession = Depends(get_session),
    user: Optional[UserProfileORM] = Depends(get_optional_user),
):
    """
    Register (or update) an Android phone for risk-rise alerts. Accepted even
    before the server's Firebase key is set, so phones that opt in early start
    receiving alerts as soon as it is.
    """
    from app.services import fcm

    row = await session.get(FcmTokenORM, body.token)
    places = [p.model_dump() for p in body.places]
    if row is None:
        row = FcmTokenORM(token=body.token, levels="{}", failures=0)
        session.add(row)
    row.user_id = user.id if user else None
    row.places = json.dumps(places)
    try:
        seen = json.loads(row.levels or "{}")
    except ValueError:
        seen = {}
    keep = {place_id(p["latitude"], p["longitude"]) for p in places}
    row.levels = json.dumps({k: v for k, v in seen.items() if user or k in keep})
    await session.commit()
    return {"subscribed": True, "sending": fcm.enabled()}


@router.post("/push/fcm/unsubscribe", status_code=status.HTTP_204_NO_CONTENT)
async def fcm_unsubscribe(body: FcmUnsubscribeRequest, session: AsyncSession = Depends(get_session)):
    await session.execute(delete(FcmTokenORM).where(FcmTokenORM.token == body.token))
    await session.commit()
