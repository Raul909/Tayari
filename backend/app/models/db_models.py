"""
SQLAlchemy ORM models — the durable, database-backed side of Tayari.

These mirror the Pydantic API schemas in ``schemas.py`` but represent rows in
Tayari's own database (Postgres on Coolify in production, SQLite locally). The routers
convert between the two so the HTTP contract the web and mobile apps depend on
never changes.
"""

from datetime import datetime

from sqlalchemy import (
    DateTime, Float, ForeignKey, Integer, String, Text, func, UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class ReportORM(Base):
    """A geotagged community field report."""

    __tablename__ = "community_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    basin_id: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(32))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    reporter_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    photo_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(),
    )

    advice: Mapped[list["AdviceORM"]] = relationship(
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="AdviceORM.created_at",
        lazy="selectin",  # eager-load advice threads without N+1 queries
    )


class AdviceORM(Base):
    """A piece of advice attached to a community report."""

    __tablename__ = "report_advice"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_id: Mapped[int] = mapped_column(
        ForeignKey("community_reports.id", ondelete="CASCADE"), index=True,
    )
    message: Mapped[str] = mapped_column(Text)
    author_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    author_role: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(),
    )

    report: Mapped["ReportORM"] = relationship(back_populates="advice")


class AlertORM(Base):
    """A record of an SMS alert that was sent."""

    __tablename__ = "alert_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    basin_id: Mapped[str] = mapped_column(String(64), index=True)
    risk_level: Mapped[str] = mapped_column(String(16))
    role: Mapped[str] = mapped_column(String(32))
    language: Mapped[str] = mapped_column(String(8))
    recipients_count: Mapped[int] = mapped_column(Integer, default=0)
    advisory_text: Mapped[str] = mapped_column(Text)
    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(),
    )


class UserProfileORM(Base):
    """User profile data linked to Supabase Auth UUID."""

    __tablename__ = "user_profiles"

    # Supabase uses UUIDs for auth.users.id, which we store as a 36-char string.
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    display_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    preferred_role: Mapped[str] = mapped_column(String(32), default="general")
    preferred_language: Mapped[str] = mapped_column(String(8), default="en")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(),
    )

    saved_basins: Mapped[list["SavedBasinORM"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )
    prefs: Mapped["UserPrefsORM"] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False, lazy="joined"
    )


class SavedBasinORM(Base):
    """A basin bookmarked by a user."""

    __tablename__ = "saved_basins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("user_profiles.id", ondelete="CASCADE"), index=True)
    basin_id: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(),
    )

    user: Mapped["UserProfileORM"] = relationship(back_populates="saved_basins")

    __table_args__ = (
        UniqueConstraint("user_id", "basin_id", name="uq_user_basin"),
    )


class UserPrefsORM(Base):
    """Notification preferences for a user."""

    __tablename__ = "user_prefs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("user_profiles.id", ondelete="CASCADE"), unique=True, index=True)
    phone_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    sms_language: Mapped[str] = mapped_column(String(8), default="en")
    sms_role: Mapped[str] = mapped_column(String(32), default="general")
    notify_risk_level: Mapped[str] = mapped_column(String(16), default="HIGH")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["UserProfileORM"] = relationship(back_populates="prefs")


class ChatMemoryORM(Base):
    """Stores conversation history for the Groq AI."""

    __tablename__ = "chat_memories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)
    basin_id: Mapped[str] = mapped_column(String(64), index=True)
    role: Mapped[str] = mapped_column(String(16))  # 'user' or 'assistant'
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class AdvisoryCacheORM(Base):
    """
    A generated advisory, persisted so the cache survives restarts.

    The in-memory cache in ``advisory.py`` is wiped every time the process
    restarts — which on the free Render tier is at least daily (overnight
    spin-down). Persisting the AI-generated advisories means a cold-started
    backend can serve the last known good advisory instantly instead of paying
    the full two-step LLM pipeline again, and can fall back to a stale-but-sane
    advisory if the LLM is unreachable. Keyed by the same
    ``basin_riskLevel_role_language`` string as the in-memory cache, so an
    entry is only ever reused for the risk level it was written for.
    """

    __tablename__ = "advisory_cache"

    cache_key: Mapped[str] = mapped_column(String(160), primary_key=True)
    advisory_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

class FeedbackORM(Base):
    """User feedback submitted via the Feedback modal."""
    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # Null for a problem report, where a rating is not asked for.
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    subject: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # Set when the person was signed in, so a reply can reach them.
    user_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    # "feedback" or "bug"; where to reply; what the app was showing (JSON).
    kind: Mapped[str | None] = mapped_column(String(16), nullable=True)
    contact: Mapped[str | None] = mapped_column(String(254), nullable=True)
    context: Mapped[str | None] = mapped_column(Text, nullable=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


# ─── Accounts ────────────────────────────────────────────────────────────────
#
# Tayari runs its own sign-in against its own database. It used to delegate to
# Supabase Auth, and the day that free project was paused every account went
# with it — sign-in, saved places and SMS settings all at once. Owning the three
# tables below is what makes an account as durable as the rest of the data.


class UserCredentialORM(Base):
    """Email and password hash for one user profile (1:1 with user_profiles)."""

    __tablename__ = "user_credentials"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("user_profiles.id", ondelete="CASCADE"), primary_key=True,
    )
    # Stored lowercased and trimmed, so uniqueness is case-insensitive.
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(),
    )
    password_changed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )


class UserSessionORM(Base):
    """
    One signed-in device. The client holds an opaque random token; only its
    SHA-256 is stored, so a leaked database row cannot be replayed as a login.
    Sliding expiry: every day of use pushes the expiry forward.
    """

    __tablename__ = "user_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("user_profiles.id", ondelete="CASCADE"), index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    user_agent: Mapped[str | None] = mapped_column(String(200), nullable=True)


class PasswordResetORM(Base):
    """A single-use, short-lived password reset token (hash only)."""

    __tablename__ = "password_resets"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("user_profiles.id", ondelete="CASCADE"), index=True,
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SavedPlaceORM(Base):
    """A location a signed-in user keeps an eye on (any coordinate, not a basin)."""

    __tablename__ = "saved_places"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("user_profiles.id", ondelete="CASCADE"), index=True,
    )
    name: Mapped[str] = mapped_column(String(160))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    country: Mapped[str | None] = mapped_column(String(80), nullable=True)
    country_code: Mapped[str | None] = mapped_column(String(2), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(),
    )

    __table_args__ = (
        UniqueConstraint("user_id", "latitude", "longitude", name="uq_user_place"),
    )


# ─── Last-known-good data ────────────────────────────────────────────────────


class SnapshotORM(Base):
    """
    The last good answer for a public read (a hazard profile, the live event
    list, a place search), kept so the API can still answer when an upstream
    feed is down or the process has just restarted. Served with its own
    timestamp, so old data is never presented as new.
    """

    __tablename__ = "snapshots"

    key: Mapped[str] = mapped_column(String(255), primary_key=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)
    body: Mapped[str] = mapped_column(Text)
    stored_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class PushSubscriptionORM(Base):
    """
    One browser that asked to be told when the risk rises at its places.

    Guests list their places here (`places`); signed-in subscribers use their
    account's saved places instead. `levels` remembers the last level seen per
    place, so a notification goes out on a rise, not on every check.
    """

    __tablename__ = "push_subscriptions"

    endpoint: Mapped[str] = mapped_column(String(600), primary_key=True)
    p256dh: Mapped[str] = mapped_column(String(200))
    auth: Mapped[str] = mapped_column(String(100))
    user_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    places: Mapped[str] = mapped_column(Text, default="[]")
    levels: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    failures: Mapped[int] = mapped_column(Integer, default=0)


class FcmTokenORM(Base):
    """
    One Android phone that asked for risk-rise alerts (Firebase Cloud
    Messaging). Same shape as PushSubscriptionORM: guests list their places,
    signed-in phones use the account's saved places.
    """

    __tablename__ = "fcm_tokens"

    token: Mapped[str] = mapped_column(String(400), primary_key=True)
    user_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    places: Mapped[str] = mapped_column(Text, default="[]")
    levels: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    failures: Mapped[int] = mapped_column(Integer, default=0)
