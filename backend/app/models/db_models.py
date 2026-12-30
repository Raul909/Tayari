"""
The tables of the database.

A new table is created at the next start. A new column in an existing table is not: add it to
the lists in app/db.py as well.
"""

from datetime import datetime

from sqlalchemy import (
    DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func,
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
        lazy="selectin",  # one query for the advice on all reports, not one for each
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
    """An alert sent by SMS, or being sent. `basin_id` is a basin, or `alert_subject()` in hazards.py."""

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
    """An account, without its email and password (UserCredentialORM)."""

    __tablename__ = "user_profiles"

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
    """
    What people asked while signed in, and what they were told. `basin_id` is a basin,
    "loc:lat,lon" for questions about a place, or "guest" for a chat from before the account.
    """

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
    Advice for a basin that the model wrote, so that it survives a restart and can stand in when
    the model is down. The key contains the risk level: advice is only used for the level that
    it was written for.
    """

    __tablename__ = "advisory_cache"

    cache_key: Mapped[str] = mapped_column(String(160), primary_key=True)
    advisory_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class FeedbackORM(Base):
    """What people sent with the feedback dialog."""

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


class UserCredentialORM(Base):
    """The email and the password hash of one account."""

    __tablename__ = "user_credentials"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("user_profiles.id", ondelete="CASCADE"), primary_key=True,
    )
    # In lower case and trimmed, so that nobody can register the same address twice.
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
    One device that is signed in. It holds a random token, and only the hash of that is here,
    so nobody can sign in with a leaked row. Each day of use moves the expiry forward.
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
    """A password reset link, as the hash of its token. It works once, and not for long."""

    __tablename__ = "password_resets"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("user_profiles.id", ondelete="CASCADE"), index=True,
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SavedPlaceORM(Base):
    """A place that someone who is signed in follows. It can be anywhere on Earth."""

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


class SnapshotORM(Base):
    """
    The last good answer to a public question (app/services/snapshots.py), for when a feed is
    down. It is served with its own time, so old data never passes for new.
    """

    __tablename__ = "snapshots"

    key: Mapped[str] = mapped_column(String(255), primary_key=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)
    body: Mapped[str] = mapped_column(Text)
    stored_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class PushSubscriptionORM(Base):
    """
    One browser that asked to be told when the risk rises at its places.

    `places` lists those of a guest. For someone who is signed in, the saved places of the
    account count. `levels` is the last level seen at each, so that only a rise is announced.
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
    One Android phone that asked for the same (Firebase Cloud Messaging). Its columns mean what
    they mean in PushSubscriptionORM.
    """

    __tablename__ = "fcm_tokens"

    token: Mapped[str] = mapped_column(String(400), primary_key=True)
    user_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    places: Mapped[str] = mapped_column(Text, default="[]")
    levels: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    failures: Mapped[int] = mapped_column(Integer, default=0)
