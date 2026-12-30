"""
The level at each place someone follows, and alerts when one rises. No account needed.

Browsers subscribe with Web Push, and the Android app with Firebase Cloud Messaging.
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_session
from app.limiter import limiter
from app.models.db_models import FcmTokenORM, PushSubscriptionORM, UserProfileORM
from app.models.hazards import LocationRef
from app.services import fcm, push
from app.services.auth import get_optional_user
from app.services.place_status import MAX_PLACES, statuses

router = APIRouter(prefix="/api", tags=["Places"])


class PlaceIn(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    name: Optional[str] = Field(default=None, max_length=160)
    country: Optional[str] = Field(default=None, max_length=80)
    country_code: Optional[str] = Field(default=None, max_length=2)


class StatusRequest(BaseModel):
    places: list[PlaceIn] = Field(max_length=MAX_PLACES)


class PushKeys(BaseModel):
    p256dh: str = Field(max_length=200)
    auth: str = Field(max_length=100)


class PushSubscription(BaseModel):
    endpoint: str = Field(max_length=600, pattern=r"^https://")
    keys: PushKeys


class SubscribeRequest(BaseModel):
    subscription: PushSubscription
    places: list[PlaceIn] = Field(default_factory=list, max_length=MAX_PLACES)


class UnsubscribeRequest(BaseModel):
    endpoint: str = Field(max_length=600)


class FcmSubscribeRequest(BaseModel):
    token: str = Field(min_length=20, max_length=400)
    places: list[PlaceIn] = Field(default_factory=list, max_length=MAX_PLACES)


class FcmUnsubscribeRequest(BaseModel):
    token: str = Field(max_length=400)


def _dumped(places: list[PlaceIn]) -> list[dict]:
    return [place.model_dump() for place in places]


@router.post("/places/status")
@limiter.limit("20/minute")
async def place_statuses(request: Request, body: StatusRequest):
    """The current level at each place (from stored assessments where possible)."""
    return await statuses([LocationRef(**place) for place in _dumped(body.places)])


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
    browser = await session.get(PushSubscriptionORM, body.subscription.endpoint)
    if browser is None:
        browser = PushSubscriptionORM(
            endpoint=body.subscription.endpoint, levels="{}", failures=0
        )
        session.add(browser)
    browser.p256dh = body.subscription.keys.p256dh
    browser.auth = body.subscription.keys.auth
    push.follow(browser, user.id if user else None, _dumped(body.places))
    await session.commit()
    return {"subscribed": True, "places": len(body.places) if not user else None}


@router.post("/push/unsubscribe", status_code=status.HTTP_204_NO_CONTENT)
async def unsubscribe(body: UnsubscribeRequest, session: AsyncSession = Depends(get_session)):
    await session.execute(delete(PushSubscriptionORM).where(PushSubscriptionORM.endpoint == body.endpoint))
    await session.commit()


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
    phone = await session.get(FcmTokenORM, body.token)
    if phone is None:
        phone = FcmTokenORM(token=body.token, levels="{}", failures=0)
        session.add(phone)
    push.follow(phone, user.id if user else None, _dumped(body.places))
    await session.commit()
    return {"subscribed": True, "sending": fcm.enabled()}


@router.post("/push/fcm/unsubscribe", status_code=status.HTTP_204_NO_CONTENT)
async def fcm_unsubscribe(body: FcmUnsubscribeRequest, session: AsyncSession = Depends(get_session)):
    await session.execute(delete(FcmTokenORM).where(FcmTokenORM.token == body.token))
    await session.commit()

