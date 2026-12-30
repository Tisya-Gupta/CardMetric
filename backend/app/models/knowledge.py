from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, Computed, ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import ARRAY, DATERANGE, JSONB, TSTZRANGE, ExcludeConstraint, Range
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import INR, QTY, RATE, Base, CreatedAt, HasId, Instant, one_of

NETWORKS = ("VISA", "MASTERCARD", "RUPAY", "AMEX", "DINERS")
VERSION_STATES = ("DRAFT", "IN_REVIEW", "APPROVED", "PUBLISHED", "SUPERSEDED")
CHANGE_REASONS = ("INITIAL", "ISSUER_CHANGE", "CORRECTION")


class CardIssuer(HasId, Base):
    __tablename__ = "card_issuers"

    name: Mapped[str] = mapped_column(String(80), unique=True)
    short_code: Mapped[str] = mapped_column(String(30), unique=True)
    website_url: Mapped[str | None] = mapped_column(Text)
    is_demo: Mapped[bool] = mapped_column(server_default=text("false"))
    created_at: Mapped[CreatedAt]


class CardProduct(HasId, Base):
    """One specific card variant. The same card on another network is another product."""

    __tablename__ = "card_products"
    __table_args__ = (
        CheckConstraint(one_of("network", NETWORKS), name="network"),
        CheckConstraint(one_of("status", ("ACTIVE", "CLOSED_TO_NEW", "RETIRED")), name="status"),
        UniqueConstraint("issuer_id", "name", "network"),
        Index(
            "ix_card_products_name_trgm",
            "name",
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
        ),
    )

    issuer_id: Mapped[UUID] = mapped_column(ForeignKey("card_issuers.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(String(100))
    network: Mapped[str] = mapped_column(String(12))
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    status: Mapped[str] = mapped_column(String(15), server_default="ACTIVE")
    summary: Mapped[str] = mapped_column(String(240), server_default="")
    official_product_url: Mapped[str] = mapped_column(Text)
    official_terms_url: Mapped[str | None] = mapped_column(Text)
    is_demo: Mapped[bool] = mapped_column(server_default=text("false"))
    created_at: Mapped[CreatedAt]

    issuer: Mapped[CardIssuer] = relationship(lazy="joined")
    versions: Mapped[list["CardRuleVersion"]] = relationship(
        back_populates="card_product", order_by="CardRuleVersion.version_number.desc()"
    )


class CardRuleVersion(HasId, Base):
    """A complete snapshot of one card's terms.

    valid_from / valid_to say when the bank applies the rules (valid_to is exclusive).
    published_at / superseded_at say when we believed them.
    """

    __tablename__ = "card_rule_versions"
    __table_args__ = (
        CheckConstraint(one_of("status", VERSION_STATES), name="status"),
        CheckConstraint(one_of("change_reason", CHANGE_REASONS), name="change_reason"),
        CheckConstraint("valid_to IS NULL OR valid_to > valid_from", name="valid_order"),
        CheckConstraint("reviewed_by IS NULL OR reviewed_by <> created_by", name="maker_checker"),
        CheckConstraint(
            "status NOT IN ('PUBLISHED','SUPERSEDED') OR "
            "(valid_from IS NOT NULL AND published_at IS NOT NULL AND content_hash IS NOT NULL "
            "AND reviewed_by IS NOT NULL)",
            name="published_complete",
        ),
        UniqueConstraint("card_product_id", "version_number"),
        ExcludeConstraint(
            ("card_product_id", "="),
            ("valid_period", "&&"),
            using="gist",
            where=text("status = 'PUBLISHED'"),
            name="no_overlapping_published",
        ),
    )

    card_product_id: Mapped[UUID] = mapped_column(ForeignKey("card_products.id", ondelete="RESTRICT"))
    version_number: Mapped[int]
    status: Mapped[str] = mapped_column(String(12), server_default="DRAFT")
    change_reason: Mapped[str] = mapped_column(String(15))
    change_summary: Mapped[str] = mapped_column(String(400), server_default="")
    valid_from: Mapped[date | None]
    valid_to: Mapped[date | None]
    valid_period: Mapped[Range[date]] = mapped_column(
        DATERANGE, Computed("daterange(valid_from, valid_to, '[)')", persisted=True)
    )
    published_at: Mapped[datetime | None] = mapped_column(Instant)
    superseded_at: Mapped[datetime | None] = mapped_column(Instant)
    knowledge_period: Mapped[Range[datetime]] = mapped_column(
        TSTZRANGE, Computed("tstzrange(published_at, superseded_at, '[)')", persisted=True)
    )
    supersedes_version_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("card_rule_versions.id", ondelete="RESTRICT")
    )
    rules_schema_version: Mapped[int] = mapped_column(server_default="1")
    points_expiry_months: Mapped[int | None]
    content_hash: Mapped[str | None] = mapped_column(String(64))
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[UUID] = mapped_column(ForeignKey("admin_users.id", ondelete="RESTRICT"))
    reviewed_by: Mapped[UUID | None] = mapped_column(ForeignKey("admin_users.id", ondelete="RESTRICT"))
    published_by: Mapped[UUID | None] = mapped_column(ForeignKey("admin_users.id", ondelete="RESTRICT"))
    created_at: Mapped[CreatedAt]

    card_product: Mapped[CardProduct] = relationship(back_populates="versions")
    caps: Mapped[list["RewardCapRow"]] = relationship(
        order_by="RewardCapRow.position", cascade="all, delete-orphan"
    )
    rules: Mapped[list["RewardRuleRow"]] = relationship(
        order_by="RewardRuleRow.position", cascade="all, delete-orphan"
    )
    sets: Mapped[list["RuleSetRow"]] = relationship(
        order_by="RuleSetRow.set_key", cascade="all, delete-orphan"
    )
    fees: Mapped[list["CardFeeRow"]] = relationship(
        order_by="CardFeeRow.position", cascade="all, delete-orphan"
    )
    redemption_options: Mapped[list["RedemptionOptionRow"]] = relationship(
        order_by="RedemptionOptionRow.position", cascade="all, delete-orphan"
    )
    unmodelled_terms: Mapped[list["UnmodelledTermRow"]] = relationship(
        order_by="UnmodelledTermRow.position", cascade="all, delete-orphan"
    )
    test_cases: Mapped[list["RuleTestCaseRow"]] = relationship(
        order_by="RuleTestCaseRow.position", cascade="all, delete-orphan"
    )
    verifications: Mapped[list["RuleVersionVerification"]] = relationship(
        order_by="RuleVersionVerification.verified_at.desc()"
    )


class VersionChild(HasId):
    position: Mapped[int]


class RewardCapRow(VersionChild, Base):
    __tablename__ = "reward_caps"
    __table_args__ = (UniqueConstraint("rule_version_id", "cap_key"),)

    rule_version_id: Mapped[UUID] = mapped_column(ForeignKey("card_rule_versions.id", ondelete="CASCADE"))
    cap_key: Mapped[str] = mapped_column(String(60))
    cap_unit: Mapped[str] = mapped_column(String(10))
    cap_amount: Mapped[Decimal] = mapped_column(QTY)
    period: Mapped[str] = mapped_column(String(20))
    interpretation_note: Mapped[str] = mapped_column(String(300), server_default="")
    citation_id: Mapped[UUID | None] = mapped_column(ForeignKey("source_citations.id", ondelete="RESTRICT"))


class RewardRuleRow(VersionChild, Base):
    __tablename__ = "reward_rules"
    __table_args__ = (
        CheckConstraint(one_of("rule_kind", ("EARN", "EXCLUSION")), name="rule_kind"),
        CheckConstraint(
            "rule_kind = 'EXCLUSION' OR (rate IS NOT NULL AND rate_basis_amount > 0)", name="earn_rate"
        ),
        UniqueConstraint("rule_version_id", "rule_key"),
    )

    rule_version_id: Mapped[UUID] = mapped_column(ForeignKey("card_rule_versions.id", ondelete="CASCADE"))
    rule_key: Mapped[str] = mapped_column(String(60))
    rule_kind: Mapped[str] = mapped_column(String(10))
    description: Mapped[str] = mapped_column(String(200))
    reward_unit: Mapped[str | None] = mapped_column(String(25))
    rate: Mapped[Decimal | None] = mapped_column(RATE)
    rate_basis_amount: Mapped[Decimal | None] = mapped_column(INR)
    rate_semantics: Mapped[str | None] = mapped_column(String(12))
    rounding_method: Mapped[str | None] = mapped_column(String(20))
    reward_base: Mapped[str | None] = mapped_column(String(20))
    min_txn_amount: Mapped[Decimal | None] = mapped_column(INR)
    per_txn_cap: Mapped[Decimal | None] = mapped_column(QTY)
    cap_id: Mapped[UUID | None] = mapped_column(ForeignKey("reward_caps.id", ondelete="CASCADE"))
    exclusive_group: Mapped[str | None] = mapped_column(String(60))
    priority: Mapped[int] = mapped_column(server_default="0")
    posting_lag_days: Mapped[int | None]
    refund_method: Mapped[str | None] = mapped_column(String(15))
    excludes_rule_keys: Mapped[list[str]] = mapped_column(ARRAY(String(60)), server_default="{}")
    citation_id: Mapped[UUID | None] = mapped_column(ForeignKey("source_citations.id", ondelete="RESTRICT"))

    cap: Mapped[RewardCapRow | None] = relationship()
    conditions: Mapped[list["RewardConditionRow"]] = relationship(
        order_by="RewardConditionRow.position", cascade="all, delete-orphan"
    )


class CardFeeRow(VersionChild, Base):
    __tablename__ = "card_fee_rules"
    __table_args__ = (UniqueConstraint("rule_version_id", "fee_key"),)

    rule_version_id: Mapped[UUID] = mapped_column(ForeignKey("card_rule_versions.id", ondelete="CASCADE"))
    fee_key: Mapped[str] = mapped_column(String(60))
    fee_type: Mapped[str] = mapped_column(String(20))
    amount: Mapped[Decimal] = mapped_column(RATE)
    gst_applicable: Mapped[bool]
    waiver_annual_spend: Mapped[Decimal | None] = mapped_column(INR)
    citation_id: Mapped[UUID | None] = mapped_column(ForeignKey("source_citations.id", ondelete="RESTRICT"))

    conditions: Mapped[list["RewardConditionRow"]] = relationship(
        order_by="RewardConditionRow.position", cascade="all, delete-orphan"
    )


class RewardConditionRow(VersionChild, Base):
    """One typed condition, owned by a reward rule or by a fee. params is validated by the rule language."""

    __tablename__ = "reward_conditions"
    __table_args__ = (
        CheckConstraint("num_nonnulls(reward_rule_id, fee_rule_id) = 1", name="one_owner"),
        CheckConstraint(one_of("operator", ("REQUIRE", "REQUIRE_NOT")), name="operator"),
    )

    reward_rule_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("reward_rules.id", ondelete="CASCADE"), index=True
    )
    fee_rule_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("card_fee_rules.id", ondelete="CASCADE"), index=True
    )
    condition_type: Mapped[str] = mapped_column(String(30))
    operator: Mapped[str] = mapped_column(String(12))
    params: Mapped[dict[str, Any]] = mapped_column(JSONB)


class RuleSetRow(HasId, Base):
    """A versioned list of partner merchants (slugs) or merchant category codes (NNNN or NNNN-NNNN)."""

    __tablename__ = "rule_sets"
    __table_args__ = (
        CheckConstraint(one_of("kind", ("MERCHANT", "MCC")), name="kind"),
        UniqueConstraint("rule_version_id", "kind", "set_key"),
    )

    rule_version_id: Mapped[UUID] = mapped_column(ForeignKey("card_rule_versions.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(10))
    set_key: Mapped[str] = mapped_column(String(60))
    members: Mapped[list[str]] = mapped_column(ARRAY(String(80)))


class RedemptionOptionRow(VersionChild, Base):
    __tablename__ = "redemption_options"
    __table_args__ = (UniqueConstraint("rule_version_id", "option_key"),)

    rule_version_id: Mapped[UUID] = mapped_column(ForeignKey("card_rule_versions.id", ondelete="CASCADE"))
    option_key: Mapped[str] = mapped_column(String(60))
    label: Mapped[str] = mapped_column(String(120))
    channel: Mapped[str] = mapped_column(String(20))
    inr_per_point: Mapped[Decimal | None] = mapped_column(RATE)
    points_per_target_unit: Mapped[Decimal | None] = mapped_column(RATE)
    target_unit_value_estimate: Mapped[Decimal | None] = mapped_column(RATE)
    min_points: Mapped[Decimal | None] = mapped_column(QTY)
    redemption_fee: Mapped[Decimal] = mapped_column(INR, server_default="0")
    fee_gst_applicable: Mapped[bool]
    monthly_cap_points: Mapped[Decimal | None] = mapped_column(QTY)
    max_share_of_booking: Mapped[Decimal | None] = mapped_column(RATE)
    is_upper_bound: Mapped[bool]
    has_conflicting_sources: Mapped[bool]
    availability: Mapped[str] = mapped_column(String(10))
    restrictions: Mapped[str] = mapped_column(String(400), server_default="")
    citation_id: Mapped[UUID | None] = mapped_column(ForeignKey("source_citations.id", ondelete="RESTRICT"))


class UnmodelledTermRow(VersionChild, Base):
    __tablename__ = "rule_unmodelled_terms"

    rule_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("card_rule_versions.id", ondelete="CASCADE"), index=True
    )
    description: Mapped[str] = mapped_column(String(400))
    impact: Mapped[str] = mapped_column(String(15))
    citation_id: Mapped[UUID | None] = mapped_column(ForeignKey("source_citations.id", ondelete="RESTRICT"))


class RuleTestCaseRow(VersionChild, Base):
    """A purchase worked out by hand. A version whose rules give another result cannot be published."""

    __tablename__ = "rule_test_cases"
    __table_args__ = (UniqueConstraint("rule_version_id", "case_key"),)

    rule_version_id: Mapped[UUID] = mapped_column(ForeignKey("card_rule_versions.id", ondelete="CASCADE"))
    case_key: Mapped[str] = mapped_column(String(60))
    description: Mapped[str] = mapped_column(String(200))
    amount: Mapped[Decimal] = mapped_column(INR)
    merchant_slug: Mapped[str | None] = mapped_column(String(80))
    category: Mapped[str] = mapped_column(String(60))
    channel: Mapped[str] = mapped_column(String(10))
    txn_type: Mapped[str] = mapped_column(String(15))
    payment_mode: Mapped[str] = mapped_column(String(15))
    mcc: Mapped[str | None] = mapped_column(String(4))
    facts: Mapped[dict[str, bool]] = mapped_column(JSONB)
    expected_points: Mapped[Decimal] = mapped_column(QTY)
    expected_cashback: Mapped[Decimal] = mapped_column(INR)


class RuleVersionVerification(HasId, Base):
    """Append-only record that somebody compared a published version with its source again."""

    __tablename__ = "source_verifications"

    rule_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("card_rule_versions.id", ondelete="RESTRICT"), index=True
    )
    verified_by: Mapped[UUID] = mapped_column(ForeignKey("admin_users.id", ondelete="RESTRICT"))
    verified_at: Mapped[datetime] = mapped_column(Instant)
    notes: Mapped[str] = mapped_column(String(400), server_default="")


class TaxRate(HasId, Base):
    """Tax is data too, so an old purchase keeps the rate of its own date."""

    __tablename__ = "tax_rates"
    __table_args__ = (UniqueConstraint("tax_key", "valid_from"),)

    tax_key: Mapped[str] = mapped_column(String(40))
    rate: Mapped[Decimal] = mapped_column(RATE)
    valid_from: Mapped[date]


class SourceDocument(HasId, Base):
    __tablename__ = "source_documents"
    __table_args__ = (CheckConstraint(one_of("retrieval_method", ("UPLOAD", "MANUAL_TEXT")), name="method"),)

    issuer_id: Mapped[UUID | None] = mapped_column(ForeignKey("card_issuers.id", ondelete="RESTRICT"))
    title: Mapped[str] = mapped_column(String(200))
    url: Mapped[str] = mapped_column(Text)
    retrieval_method: Mapped[str] = mapped_column(String(15))
    retrieved_at: Mapped[datetime] = mapped_column(Instant)
    content_sha256: Mapped[str] = mapped_column(String(64), unique=True)
    byte_size: Mapped[int]
    storage_key: Mapped[str | None] = mapped_column(String(120))
    pages: Mapped[list[str]] = mapped_column(JSONB)
    is_demo: Mapped[bool] = mapped_column(server_default=text("false"))
    created_by: Mapped[UUID] = mapped_column(ForeignKey("admin_users.id", ondelete="RESTRICT"))

    issuer: Mapped[CardIssuer | None] = relationship(lazy="joined")


class SourceCitation(HasId, Base):
    """An exact quote. quote_verified means the text was found in the stored document."""

    __tablename__ = "source_citations"

    source_document_id: Mapped[UUID] = mapped_column(
        ForeignKey("source_documents.id", ondelete="RESTRICT"), index=True
    )
    page: Mapped[int]
    quoted_text: Mapped[str] = mapped_column(Text)
    quote_verified: Mapped[bool]
    reviewer_note: Mapped[str] = mapped_column(String(400), server_default="")
    created_by: Mapped[UUID] = mapped_column(ForeignKey("admin_users.id", ondelete="RESTRICT"))
    created_at: Mapped[CreatedAt]

    document: Mapped[SourceDocument] = relationship(lazy="joined")


class ExtractionCandidate(HasId, Base):
    """A machine proposal. It has no effect until an editor accepts it into a draft."""

    __tablename__ = "extraction_candidates"
    __table_args__ = (
        CheckConstraint(one_of("review_status", ("PENDING", "ACCEPTED", "REJECTED")), name="review_status"),
        CheckConstraint(one_of("triage", ("GREEN", "AMBER", "RED")), name="triage"),
    )

    source_document_id: Mapped[UUID] = mapped_column(
        ForeignKey("source_documents.id", ondelete="CASCADE"), index=True
    )
    candidate_type: Mapped[str] = mapped_column(String(20))
    proposed: Mapped[dict[str, Any]] = mapped_column(JSONB)
    quote: Mapped[str] = mapped_column(Text)
    page: Mapped[int]
    checks: Mapped[dict[str, bool]] = mapped_column(JSONB)
    triage: Mapped[str] = mapped_column(String(6))
    extractor: Mapped[str] = mapped_column(String(80))
    review_status: Mapped[str] = mapped_column(String(10), server_default="PENDING")
    reviewed_by: Mapped[UUID | None] = mapped_column(ForeignKey("admin_users.id", ondelete="RESTRICT"))
    rule_version_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("card_rule_versions.id", ondelete="SET NULL")
    )
    created_at: Mapped[CreatedAt]


class UserCard(HasId, Base):
    """Which card variant a user holds. There is deliberately no field for any card number."""

    __tablename__ = "user_cards"
    __table_args__ = (
        CheckConstraint("statement_day BETWEEN 1 AND 31", name="statement_day"),
        Index(
            "uq_user_cards_active",
            "user_id",
            "card_product_id",
            unique=True,
            postgresql_where=text("removed_at IS NULL"),
        ),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    card_product_id: Mapped[UUID] = mapped_column(ForeignKey("card_products.id", ondelete="RESTRICT"))
    nickname: Mapped[str | None] = mapped_column(String(40))
    statement_day: Mapped[int | None]
    added_at: Mapped[CreatedAt]
    removed_at: Mapped[datetime | None] = mapped_column(Instant)

    card_product: Mapped[CardProduct] = relationship(lazy="joined")
