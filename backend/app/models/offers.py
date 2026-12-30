from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import INR, RATE, Base, CreatedAt, HasId, Instant, one_of
from app.models.knowledge import SourceCitation
from app.models.merchants import Merchant

OFFER_STATES = ("DRAFT", "IN_REVIEW", "PUBLISHED", "WITHDRAWN")


class MerchantOffer(HasId, Base):
    """A time-limited promotion. Conditions use the rule language. Published offers never change."""

    __tablename__ = "merchant_offers"
    __table_args__ = (
        CheckConstraint(one_of("status", OFFER_STATES), name="status"),
        CheckConstraint(one_of("offer_type", ("INSTANT_DISCOUNT", "POSTED_CASHBACK")), name="offer_type"),
        CheckConstraint(one_of("value_type", ("FLAT", "PERCENT")), name="value_type"),
        CheckConstraint("value > 0 AND (value_type = 'FLAT' OR value <= 100)", name="value"),
        CheckConstraint("last_day >= first_day", name="dates"),
        CheckConstraint("reviewed_by IS NULL OR reviewed_by <> created_by", name="maker_checker"),
        CheckConstraint("status <> 'PUBLISHED' OR citation_id IS NOT NULL", name="published_has_source"),
        Index("ix_merchant_offers_lookup", "merchant_id", "first_day", "last_day", postgresql_where=text("status = 'PUBLISHED'")),
    )  # fmt: skip

    merchant_id: Mapped[UUID | None] = mapped_column(ForeignKey("merchants.id", ondelete="RESTRICT"))
    title: Mapped[str] = mapped_column(String(120))
    offer_type: Mapped[str] = mapped_column(String(20))
    value_type: Mapped[str] = mapped_column(String(10))
    value: Mapped[Decimal] = mapped_column(RATE)
    max_benefit: Mapped[Decimal | None] = mapped_column(INR)
    conditions: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    once_per_card: Mapped[bool] = mapped_column(server_default=text("false"))
    card_rewards_policy: Mapped[str] = mapped_column(String(20), server_default="REWARDS_ON_NET")
    first_day: Mapped[date]
    last_day: Mapped[date]
    posting_lag_days: Mapped[int] = mapped_column(server_default="60")
    status: Mapped[str] = mapped_column(String(10), server_default="DRAFT")
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    citation_id: Mapped[UUID | None] = mapped_column(ForeignKey("source_citations.id", ondelete="RESTRICT"))
    is_demo: Mapped[bool] = mapped_column(server_default=text("false"))
    created_by: Mapped[UUID] = mapped_column(ForeignKey("admin_users.id", ondelete="RESTRICT"))
    reviewed_by: Mapped[UUID | None] = mapped_column(ForeignKey("admin_users.id", ondelete="RESTRICT"))
    published_at: Mapped[datetime | None] = mapped_column(Instant)
    withdrawn_at: Mapped[datetime | None] = mapped_column(Instant)
    created_at: Mapped[CreatedAt]

    merchant: Mapped[Merchant | None] = relationship(lazy="joined")
    citation: Mapped[SourceCitation | None] = relationship(lazy="joined")


class OfferCompatibility(Base):
    """Two offers that are confirmed to combine. A missing row means they do not."""

    __tablename__ = "offer_compatibility"
    __table_args__ = (CheckConstraint("first_offer_id < second_offer_id", name="ordered"),)

    first_offer_id: Mapped[UUID] = mapped_column(
        ForeignKey("merchant_offers.id", ondelete="CASCADE"), primary_key=True
    )
    second_offer_id: Mapped[UUID] = mapped_column(
        ForeignKey("merchant_offers.id", ondelete="CASCADE"), primary_key=True
    )
    confirmed_by: Mapped[UUID] = mapped_column(ForeignKey("admin_users.id", ondelete="RESTRICT"))
    created_at: Mapped[CreatedAt]
