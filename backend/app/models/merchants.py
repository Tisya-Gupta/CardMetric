from datetime import date
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, HasId, one_of


class SpendCategory(Base):
    __tablename__ = "spend_categories"
    __table_args__ = (
        CheckConstraint(
            one_of(
                "portfolio_group",
                ("ONLINE_SHOPPING", "OFFLINE_SHOPPING", "DINING", "TRAVEL", "ENTERTAINMENT", "OTHER"),
            ),
            name="portfolio_group",
        ),
    )

    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    label: Mapped[str] = mapped_column(String(60))
    portfolio_group: Mapped[str] = mapped_column(String(20))
    txn_type: Mapped[str] = mapped_column(String(15), server_default="PURCHASE")
    position: Mapped[int]


class Merchant(HasId, Base):
    __tablename__ = "merchants"
    __table_args__ = (
        CheckConstraint(one_of("channel", ("ONLINE", "OFFLINE", "BOTH")), name="channel"),
        Index(
            "ix_merchants_name_trgm", "name", postgresql_using="gin", postgresql_ops={"name": "gin_trgm_ops"}
        ),
    )

    name: Mapped[str] = mapped_column(String(100), unique=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    channel: Mapped[str] = mapped_column(String(10))
    primary_domain: Mapped[str | None] = mapped_column(Text, unique=True)
    default_category: Mapped[str] = mapped_column(ForeignKey("spend_categories.key", ondelete="RESTRICT"))
    is_demo: Mapped[bool] = mapped_column(server_default=text("false"))
    created_at: Mapped[CreatedAt]

    aliases: Mapped[list["MerchantAlias"]] = relationship(cascade="all, delete-orphan")
    mcc_evidence: Mapped[list["MerchantMccEvidence"]] = relationship(cascade="all, delete-orphan")


class MerchantAlias(Base):
    __tablename__ = "merchant_aliases"

    alias: Mapped[str] = mapped_column(String(100), primary_key=True)
    merchant_id: Mapped[UUID] = mapped_column(ForeignKey("merchants.id", ondelete="CASCADE"), index=True)


class MerchantMccEvidence(HasId, Base):
    """What we know about the category code a shop's bank uses. Rarely certain before payment."""

    __tablename__ = "merchant_mcc_evidence"
    __table_args__ = (
        CheckConstraint(one_of("confidence", ("CONFIRMED", "LIKELY", "POSSIBLE")), name="confidence"),
        CheckConstraint("mcc ~ '^[0-9]{4}$'", name="mcc"),
        UniqueConstraint("merchant_id", "mcc"),
    )

    merchant_id: Mapped[UUID] = mapped_column(ForeignKey("merchants.id", ondelete="CASCADE"))
    mcc: Mapped[str] = mapped_column(String(4))
    confidence: Mapped[str] = mapped_column(String(10))
    observed_on: Mapped[date]
    notes: Mapped[str] = mapped_column(String(300), server_default="")
