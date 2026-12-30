from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import INR, Base, CreatedAt, HasId, UpdatedAt, one_of
from app.models.knowledge import CardProduct

_ACTIVE = "status IN ('NEW', 'SAVED')"


class SpendProfile(Base):
    """What the user says they usually spend per month. Optional, and only used as an estimate."""

    __tablename__ = "spend_profiles"
    __table_args__ = (CheckConstraint("monthly_amount > 0", name="amount"),)

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    category: Mapped[str] = mapped_column(
        ForeignKey("spend_categories.key", ondelete="RESTRICT"), primary_key=True
    )
    monthly_amount: Mapped[Decimal] = mapped_column(INR)
    updated_at: Mapped[UpdatedAt]


class CardRecommendation(HasId, Base):
    """The outcome of one advisor analysis. The figures are kept as they were calculated."""

    __tablename__ = "card_recommendations"
    __table_args__ = (
        CheckConstraint(one_of("rec_type", ("ADD_CARD", "NO_CHANGE")), name="type"),
        CheckConstraint(one_of("confidence", ("LOW", "MEDIUM", "HIGH")), name="confidence"),
        CheckConstraint(one_of("status", ("NEW", "SAVED", "DISMISSED", "OUTDATED")), name="status"),
        CheckConstraint("rec_type = 'NO_CHANGE' OR card_product_id IS NOT NULL", name="card"),
        Index("ix_card_recommendations_history", "user_id", text("id DESC")),
        # Never more than one open suggestion for a new card.
        Index(
            "uq_card_recommendations_active", "user_id", unique=True,
            postgresql_where=text(f"rec_type = 'ADD_CARD' AND {_ACTIVE}"),
        ),
    )  # fmt: skip

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    rec_type: Mapped[str] = mapped_column(String(10))
    # The suggested card, or the best one tested when nothing is suggested.
    card_product_id: Mapped[UUID | None] = mapped_column(ForeignKey("card_products.id", ondelete="RESTRICT"))
    rule_version_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("card_rule_versions.id", ondelete="RESTRICT")
    )
    confidence: Mapped[str] = mapped_column(String(6))
    yearly_spend: Mapped[Decimal] = mapped_column(INR)
    current_value: Mapped[Decimal] = mapped_column(INR)
    threshold: Mapped[Decimal] = mapped_column(INR)
    net_benefit: Mapped[Decimal | None] = mapped_column(INR)
    # Basis of the data, the simulation per category and the other cards tested.
    breakdown: Mapped[dict[str, Any]] = mapped_column(JSONB)
    basis_hash: Mapped[str] = mapped_column(String(64))
    engine_version: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(10))
    dismiss_reason: Mapped[str | None] = mapped_column(String(200))
    hidden_until: Mapped[date | None]
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]

    card_product: Mapped[CardProduct | None] = relationship(lazy="joined")
