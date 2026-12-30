from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import ARRAY, CITEXT, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import RATE, Base, CreatedAt, HasId, Instant, UpdatedAt, one_of

CONSENT_PURPOSES = ("CORE_SERVICE", "REWARD_REMINDERS", "AI_NARRATION")
VALUATION_PROFILES = ("CONSERVATIVE", "PRACTICAL", "TRAVEL", "CUSTOM")
ADMIN_ROLES = ("EDITOR", "REVIEWER", "SUPERADMIN")


class User(HasId, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(one_of("valuation_profile", VALUATION_PROFILES), name="valuation_profile"),
        CheckConstraint(
            "valuation_profile <> 'CUSTOM' OR custom_inr_per_point IS NOT NULL", name="custom_needs_value"
        ),
    )

    email: Mapped[str] = mapped_column(CITEXT, unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    display_name: Mapped[str] = mapped_column(String(80))
    email_verified_at: Mapped[datetime | None] = mapped_column(Instant)
    onboarded_at: Mapped[datetime | None] = mapped_column(Instant)
    valuation_profile: Mapped[str] = mapped_column(String(20), server_default="PRACTICAL")
    custom_inr_per_point: Mapped[Any | None] = mapped_column(RATE)
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]


class AdminUser(HasId, Base):
    __tablename__ = "admin_users"
    __table_args__ = (
        CheckConstraint("roles <@ ARRAY['EDITOR','REVIEWER','SUPERADMIN']::varchar[]", name="roles"),
    )

    email: Mapped[str] = mapped_column(CITEXT, unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    display_name: Mapped[str] = mapped_column(String(80))
    roles: Mapped[list[str]] = mapped_column(ARRAY(String(20)))
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    created_at: Mapped[CreatedAt]


class AuthSession(HasId, Base):
    """A login session. The browser holds the token; only its hash is stored."""

    __tablename__ = "auth_sessions"
    __table_args__ = (
        CheckConstraint("num_nonnulls(user_id, admin_user_id) = 1", name="one_owner"),
        Index("ix_auth_sessions_expires_at", "expires_at"),
    )

    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    admin_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("admin_users.id", ondelete="CASCADE"), index=True
    )
    expires_at: Mapped[datetime] = mapped_column(Instant)
    created_at: Mapped[CreatedAt]


class AccountToken(HasId, Base):
    """Single-use links for email verification and password reset."""

    __tablename__ = "account_tokens"
    __table_args__ = (CheckConstraint(one_of("purpose", ("VERIFY_EMAIL", "RESET_PASSWORD")), name="purpose"),)

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(20))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(Instant)
    used_at: Mapped[datetime | None] = mapped_column(Instant)
    created_at: Mapped[CreatedAt]


class UserConsent(HasId, Base):
    """Append-only consent ledger. The latest row per purpose is the current state."""

    __tablename__ = "user_consents"
    __table_args__ = (
        CheckConstraint(one_of("purpose", CONSENT_PURPOSES), name="purpose"),
        CheckConstraint(one_of("action", ("GRANTED", "WITHDRAWN")), name="action"),
        Index("ix_user_consents_lookup", "user_id", "purpose", "recorded_at"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    purpose: Mapped[str] = mapped_column(String(30))
    action: Mapped[str] = mapped_column(String(10))
    notice_version: Mapped[str] = mapped_column(String(20))
    recorded_at: Mapped[CreatedAt]


class UserFact(Base):
    """User-stated facts that change eligibility, such as a store membership."""

    __tablename__ = "user_facts"

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    fact_key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[bool]
    updated_at: Mapped[UpdatedAt]


class AuditLog(Base):
    """Append-only and hash-chained. Contains no personal financial data."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        CheckConstraint(one_of("actor_type", ("USER", "ADMIN", "SYSTEM")), name="actor_type"),
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    occurred_at: Mapped[datetime] = mapped_column(Instant)
    actor_type: Mapped[str] = mapped_column(String(10))
    actor_id: Mapped[UUID | None]
    action: Mapped[str] = mapped_column(String(60))
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[UUID | None]
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    ip_hash: Mapped[str | None] = mapped_column(String(64))
    prev_hash: Mapped[str] = mapped_column(String(64))
    row_hash: Mapped[str] = mapped_column(String(64))
