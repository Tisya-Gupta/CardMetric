from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import INR, QTY, Base, CreatedAt, HasId, one_of
from app.models.knowledge import CardProduct


class CalculationTrace(HasId, Base):
    """The stored steps of one calculation. Explanations read this and never recompute."""

    __tablename__ = "calculation_traces"

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    engine_version: Mapped[str] = mapped_column(String(20))
    trace_hash: Mapped[str] = mapped_column(String(64))
    trace: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[CreatedAt]


class PurchaseScenario(HasId, Base):
    """A planned purchase and the comparison made for it. Answering a question creates a new, linked one."""

    __tablename__ = "purchase_scenarios"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint(one_of("channel", ("ONLINE", "OFFLINE")), name="channel"),
        Index("ix_purchase_scenarios_history", "user_id", text("id DESC")),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    parent_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("purchase_scenarios.id", ondelete="SET NULL"), index=True
    )
    product: Mapped[str | None] = mapped_column(String(120))
    merchant_id: Mapped[UUID | None] = mapped_column(ForeignKey("merchants.id", ondelete="RESTRICT"))
    merchant_name: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(ForeignKey("spend_categories.key", ondelete="RESTRICT"))
    amount: Mapped[Decimal] = mapped_column(INR)
    purchase_date: Mapped[date]
    channel: Mapped[str] = mapped_column(String(10))
    payment_mode: Mapped[str] = mapped_column(String(15))
    emi_months: Mapped[int | None]
    # Everything the engine received except the rules, which are referenced by version.
    inputs: Mapped[dict[str, Any]] = mapped_column(JSONB)
    input_hash: Mapped[str] = mapped_column(String(64))
    engine_version: Mapped[str] = mapped_column(String(20))
    rankings: Mapped[dict[str, Any]] = mapped_column(JSONB)
    questions: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    created_at: Mapped[CreatedAt]

    options: Mapped[list["PurchaseOption"]] = relationship(
        order_by="PurchaseOption.position", cascade="all, delete-orphan"
    )


class PurchaseOption(HasId, Base):
    """The stored result for one card, with one set of offers."""

    __tablename__ = "purchase_option_results"
    __table_args__ = (
        CheckConstraint(
            one_of("status", ("ELIGIBLE", "UNCERTAIN", "UNSUPPORTED", "INELIGIBLE")), name="status"
        ),
        UniqueConstraint("scenario_id", "position"),
    )

    scenario_id: Mapped[UUID] = mapped_column(ForeignKey("purchase_scenarios.id", ondelete="CASCADE"))
    position: Mapped[int]
    option_key: Mapped[str] = mapped_column(String(400))
    card_product_id: Mapped[UUID] = mapped_column(ForeignKey("card_products.id", ondelete="RESTRICT"))
    user_card_id: Mapped[UUID] = mapped_column(ForeignKey("user_cards.id", ondelete="CASCADE"), index=True)
    rule_version_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("card_rule_versions.id", ondelete="RESTRICT")
    )
    status: Mapped[str] = mapped_column(String(12))
    reason: Mapped[str | None] = mapped_column(String(40))
    confidence: Mapped[str | None] = mapped_column(String(6))
    offers: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    amount_payable: Mapped[Decimal | None] = mapped_column(INR)
    reward_value: Mapped[Decimal | None] = mapped_column(INR)
    effective_cost: Mapped[Decimal | None] = mapped_column(INR)
    effective_cost_worst: Mapped[Decimal | None] = mapped_column(INR)
    effective_cost_best: Mapped[Decimal | None] = mapped_column(INR)
    points: Mapped[Decimal | None] = mapped_column(QTY)
    trace_id: Mapped[UUID | None] = mapped_column(ForeignKey("calculation_traces.id", ondelete="SET NULL"))
    reworded_summary: Mapped[str | None]

    card_product: Mapped[CardProduct] = relationship(lazy="joined")
    calculation: Mapped[CalculationTrace | None] = relationship()


class RewardValuationRecord(HasId, Base):
    """What a user asked us to value on the point value screen, with the rules used."""

    __tablename__ = "reward_valuation_records"

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    card_product_id: Mapped[UUID] = mapped_column(ForeignKey("card_products.id", ondelete="RESTRICT"))
    rule_version_id: Mapped[UUID] = mapped_column(ForeignKey("card_rule_versions.id", ondelete="RESTRICT"))
    profile: Mapped[str] = mapped_column(String(20))
    option_key: Mapped[str | None] = mapped_column(String(60))
    points: Mapped[Decimal] = mapped_column(QTY)
    value: Mapped[Decimal] = mapped_column(INR)
    created_at: Mapped[CreatedAt]
