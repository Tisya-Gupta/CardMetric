from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint, Uuid, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import INR, QTY, Base, CreatedAt, HasId, Instant, UpdatedAt, one_of
from app.models.knowledge import UserCard
from app.models.purchases import CalculationTrace

PREDICTION_KINDS = (
    "AT_RECOMMENDATION", "AT_TRANSACTION", "REVISED_FACTS", "REVISED_CAP_ALLOCATION", "REVISED_ADJUSTMENT",
    "REVISED_RULE_CORRECTION",
)  # fmt: skip
RECONCILIATION_STATES = (
    "AWAITING_REWARDS", "MATCHED", "EXPLAINED_DIFFERENCE", "NEEDS_INVESTIGATION",
    "INSUFFICIENT_INFORMATION", "INVALIDATED_BY_REFUND",
)  # fmt: skip


class Transaction(HasId, Base):
    """A purchase the user made and typed in. Nothing here is read from a bank."""

    __tablename__ = "user_transactions"
    __table_args__ = (
        CheckConstraint("amount_charged > 0", name="amount"),
        CheckConstraint("original_price IS NULL OR original_price >= amount_charged", name="original_price"),
        CheckConstraint(one_of("channel", ("ONLINE", "OFFLINE")), name="channel"),
        CheckConstraint("reported_mcc ~ '^[0-9]{4}$'", name="mcc"),
        UniqueConstraint("user_id", "client_key"),
        Index("ix_user_transactions_history", "user_id", text("transaction_date DESC"), text("id DESC")),
        Index("ix_user_transactions_card", "user_card_id", "transaction_date"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    user_card_id: Mapped[UUID] = mapped_column(ForeignKey("user_cards.id", ondelete="CASCADE"))
    # Made by the form, so that saving twice stores one purchase.
    client_key: Mapped[UUID]
    scenario_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("purchase_scenarios.id", ondelete="SET NULL"), index=True
    )
    # The offers of the comparison that the user says they received.
    offer_ids: Mapped[list[UUID]] = mapped_column(ARRAY(Uuid))
    product: Mapped[str | None] = mapped_column(String(120))
    merchant_id: Mapped[UUID | None] = mapped_column(ForeignKey("merchants.id", ondelete="RESTRICT"))
    merchant_name: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(ForeignKey("spend_categories.key", ondelete="RESTRICT"))
    transaction_date: Mapped[date]
    amount_charged: Mapped[Decimal] = mapped_column(INR)
    original_price: Mapped[Decimal | None] = mapped_column(INR)
    channel: Mapped[str] = mapped_column(String(10))
    payment_mode: Mapped[str] = mapped_column(String(15))
    emi_months: Mapped[int | None]
    reported_mcc: Mapped[str | None] = mapped_column(String(4))
    note: Mapped[str | None] = mapped_column(String(500))
    # Facts about the user on the day of recording, and limits they told us about.
    facts: Mapped[dict[str, bool]] = mapped_column(JSONB)
    stated_usage: Mapped[dict[str, str]] = mapped_column(JSONB)
    # Answers to verification questions: YES, NO or NOT_SURE.
    replies: Mapped[dict[str, str]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    reminded_at: Mapped[datetime | None] = mapped_column(Instant)
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]

    user_card: Mapped[UserCard] = relationship(lazy="joined")
    adjustments: Mapped[list["TransactionAdjustment"]] = relationship(
        order_by="TransactionAdjustment.id", cascade="all, delete-orphan", passive_deletes=True
    )
    predictions: Mapped[list["RewardPrediction"]] = relationship(
        order_by="RewardPrediction.sequence", cascade="all, delete-orphan", passive_deletes=True
    )
    actual_rewards: Mapped[list["ActualReward"]] = relationship(
        order_by="ActualReward.id", cascade="all, delete-orphan", passive_deletes=True
    )
    reconciliations: Mapped[list["RewardReconciliation"]] = relationship(
        order_by="RewardReconciliation.sequence", cascade="all, delete-orphan", passive_deletes=True
    )


class TransactionAdjustment(HasId, Base):
    """Money that came back: a refund, a reversal or a chargeback."""

    __tablename__ = "transaction_adjustments"
    __table_args__ = (
        CheckConstraint(one_of("adjustment_type", ("REFUND", "REVERSAL", "CHARGEBACK")), name="type"),
        CheckConstraint("amount > 0", name="amount"),
    )

    transaction_id: Mapped[UUID] = mapped_column(
        ForeignKey("user_transactions.id", ondelete="CASCADE"), index=True
    )
    adjustment_type: Mapped[str] = mapped_column(String(12))
    amount: Mapped[Decimal] = mapped_column(INR)
    adjustment_date: Mapped[date]
    created_at: Mapped[CreatedAt]


class RewardPrediction(HasId, Base):
    """What we expected at one moment. Never changed: a new fact adds a new row."""

    __tablename__ = "reward_predictions"
    __table_args__ = (
        CheckConstraint(one_of("kind", PREDICTION_KINDS), name="kind"),
        UniqueConstraint("transaction_id", "sequence"),
    )

    transaction_id: Mapped[UUID] = mapped_column(ForeignKey("user_transactions.id", ondelete="CASCADE"))
    sequence: Mapped[int]
    kind: Mapped[str] = mapped_column(String(30))
    rule_version_id: Mapped[UUID] = mapped_column(ForeignKey("card_rule_versions.id", ondelete="RESTRICT"))
    reward_unit: Mapped[str] = mapped_column(String(25))
    expected: Mapped[Decimal] = mapped_column(QTY)
    worst: Mapped[Decimal] = mapped_column(QTY)
    best: Mapped[Decimal] = mapped_column(QTY)
    reward_value: Mapped[Decimal] = mapped_column(INR)
    components: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    expected_post_by: Mapped[date]
    trace_id: Mapped[UUID] = mapped_column(ForeignKey("calculation_traces.id", ondelete="CASCADE"))
    created_at: Mapped[CreatedAt]

    calculation: Mapped[CalculationTrace] = relationship()


class ActualReward(HasId, Base):
    """Rewards the user saw credited. A negative quantity is a reversal."""

    __tablename__ = "actual_rewards"

    transaction_id: Mapped[UUID] = mapped_column(
        ForeignKey("user_transactions.id", ondelete="CASCADE"), index=True
    )
    reward_unit: Mapped[str] = mapped_column(String(25))
    quantity: Mapped[Decimal] = mapped_column(QTY)
    credited_on: Mapped[date]
    created_at: Mapped[CreatedAt]


class RewardReconciliation(HasId, Base):
    """The outcome of one check. Checking again adds a row, so the history stays readable."""

    __tablename__ = "reward_reconciliations"
    __table_args__ = (
        CheckConstraint(one_of("status", RECONCILIATION_STATES), name="status"),
        UniqueConstraint("transaction_id", "sequence"),
    )

    transaction_id: Mapped[UUID] = mapped_column(ForeignKey("user_transactions.id", ondelete="CASCADE"))
    prediction_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("reward_predictions.id", ondelete="CASCADE"), index=True
    )
    sequence: Mapped[int]
    status: Mapped[str] = mapped_column(String(25))
    confidence: Mapped[str] = mapped_column(String(10))
    causes: Mapped[list[str]] = mapped_column(ARRAY(String(40)))
    expected: Mapped[Decimal | None] = mapped_column(QTY)
    actual: Mapped[Decimal | None] = mapped_column(QTY)
    report: Mapped[dict[str, Any]] = mapped_column(JSONB)
    engine_version: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[CreatedAt]
