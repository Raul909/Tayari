"""
Signed-in user routes: profile, saved places, saved basins and SMS preferences.
Every route here needs a Tayari session (app/services/auth.py).
"""

from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from app.limiter import limiter

from app.db import get_session
from app.models.db_models import (
    SavedBasinORM, SavedPlaceORM, UserCredentialORM, UserPrefsORM, UserProfileORM,
)
from app.models.schemas import (
    SavedPlaceCreate, SavedPlaceResponse, UserProfile, UserPrefsResponse,
    UserPrefsUpdate, SavedBasinResponse, UserProfileUpdate,
    canonical_language,
)

MAX_SAVED_PLACES = 25
from app.services.auth import get_current_user

router = APIRouter(prefix="/api/user", tags=["User"])


@router.get("/me", response_model=UserProfile)
@limiter.limit("20/minute")
async def get_my_profile(
    request: Request,
    user: UserProfileORM = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """The signed-in user's profile."""
    cred = await session.get(UserCredentialORM, user.id)
    return UserProfile(
        id=user.id, email=cred.email if cred else None, display_name=user.display_name,
        preferred_role=user.preferred_role, preferred_language=canonical_language(user.preferred_language),
        created_at=user.created_at,
    )


@router.put("/me", response_model=UserProfile)
@limiter.limit("20/minute")
async def update_my_profile(
    request: Request,
    update: UserProfileUpdate,
    user: UserProfileORM = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Update profile information."""
    if update.display_name is not None:
        user.display_name = update.display_name
    if update.preferred_role is not None:
        user.preferred_role = update.preferred_role.value
    if update.preferred_language is not None:
        user.preferred_language = update.preferred_language.value

    await session.commit()
    await session.refresh(user)
    cred = await session.get(UserCredentialORM, user.id)
    return UserProfile(
        id=user.id, email=cred.email if cred else None, display_name=user.display_name,
        preferred_role=user.preferred_role, preferred_language=canonical_language(user.preferred_language),
        created_at=user.created_at,
    )


# ─── Saved places (any coordinate) ───────────────────────────────────────────


@router.get("/places", response_model=list[SavedPlaceResponse])
@limiter.limit("30/minute")
async def list_places(
    request: Request,
    user: UserProfileORM = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Places the user keeps an eye on, oldest first."""
    rows = await session.scalars(
        select(SavedPlaceORM).where(SavedPlaceORM.user_id == user.id).order_by(SavedPlaceORM.id)
    )
    return rows.all()


@router.post("/places", response_model=SavedPlaceResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("20/minute")
async def save_place(
    request: Request,
    place: SavedPlaceCreate,
    user: UserProfileORM = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Save a place. Saving one that is already saved returns the existing entry."""
    lat, lon = round(place.latitude, 4), round(place.longitude, 4)
    existing = await session.scalar(
        select(SavedPlaceORM)
        .where(SavedPlaceORM.user_id == user.id)
        .where(SavedPlaceORM.latitude == lat)
        .where(SavedPlaceORM.longitude == lon)
    )
    if existing:
        return existing
    count = len((await session.scalars(
        select(SavedPlaceORM.id).where(SavedPlaceORM.user_id == user.id)
    )).all())
    if count >= MAX_SAVED_PLACES:
        raise HTTPException(
            status_code=409,
            detail=f"You can keep up to {MAX_SAVED_PLACES} places. Remove one to add another.",
        )
    row = SavedPlaceORM(
        user_id=user.id, name=place.name.strip()[:160], latitude=lat, longitude=lon,
        country=place.country, country_code=(place.country_code or None) and place.country_code.upper(),
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


@router.delete("/places/{place_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("20/minute")
async def remove_place(
    request: Request,
    place_id: int,
    user: UserProfileORM = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    await session.execute(
        delete(SavedPlaceORM)
        .where(SavedPlaceORM.user_id == user.id)
        .where(SavedPlaceORM.id == place_id)
    )
    await session.commit()


@router.get("/basins", response_model=list[SavedBasinResponse])
@limiter.limit("20/minute")
async def get_saved_basins(
    request: Request,
    user: UserProfileORM = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get a list of basins the user has saved."""
    result = await session.execute(
        select(SavedBasinORM).where(SavedBasinORM.user_id == user.id)
    )
    return result.scalars().all()


@router.post("/basins/{basin_id}", response_model=SavedBasinResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("20/minute")
async def save_basin(
    request: Request,
    basin_id: str,
    user: UserProfileORM = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Save/bookmark a basin."""
    # Check if already saved
    existing = await session.execute(
        select(SavedBasinORM)
        .where(SavedBasinORM.user_id == user.id)
        .where(SavedBasinORM.basin_id == basin_id)
    )
    if existing.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Basin already saved."
        )

    saved_basin = SavedBasinORM(user_id=user.id, basin_id=basin_id)
    session.add(saved_basin)
    await session.commit()
    await session.refresh(saved_basin)
    return saved_basin


@router.delete("/basins/{basin_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("20/minute")
async def remove_saved_basin(
    request: Request,
    basin_id: str,
    user: UserProfileORM = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Remove a saved basin."""
    await session.execute(
        delete(SavedBasinORM)
        .where(SavedBasinORM.user_id == user.id)
        .where(SavedBasinORM.basin_id == basin_id)
    )
    await session.commit()


@router.get("/prefs", response_model=UserPrefsResponse)
@limiter.limit("20/minute")
async def get_user_prefs(
    request: Request,
    user: UserProfileORM = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get user SMS and notification preferences."""
    if not user.prefs:
        # Return defaults if no row exists yet
        return UserPrefsResponse(
            phone_number=None,
            sms_language="en",
            sms_role="general",
            notify_risk_level="HIGH"
        )
    return user.prefs


@router.put("/prefs", response_model=UserPrefsResponse)
@limiter.limit("20/minute")
async def update_user_prefs(
    request: Request,
    prefs_update: UserPrefsUpdate,
    user: UserProfileORM = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Update user SMS and notification preferences."""
    if not user.prefs:
        user.prefs = UserPrefsORM(user_id=user.id)
        session.add(user.prefs)
    
    update_data = prefs_update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(user.prefs, key, value)

    await session.commit()
    await session.refresh(user.prefs)
    return user.prefs
