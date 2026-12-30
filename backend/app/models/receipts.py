from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, HasId, one_of


class Receipt(HasId, Base):
    """An uploaded receipt until the user confirms it. Afterwards only the link to the purchase is left."""

    __tablename__ = "receipts"
    __table_args__ = (
        CheckConstraint(one_of("kind", ("IMAGE", "PDF")), name="kind"),
        CheckConstraint(one_of("status", ("WAITING", "CONFIRMED")), name="status"),
        CheckConstraint(
            "status = 'WAITING' OR (storage_key IS NULL AND lines = '[]'::jsonb AND suggestion = '{}'::jsonb)",
            name="emptied",
        ),
        Index("ix_receipts_waiting", "user_id", text("id DESC")),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(5))
    status: Mapped[str] = mapped_column(String(10))
    # Pictures only. The text of a PDF is read once and the file itself is never stored.
    storage_key: Mapped[str | None] = mapped_column(String(120), unique=True)
    lines: Mapped[list[str]] = mapped_column(JSONB)
    suggestion: Mapped[dict[str, Any]] = mapped_column(JSONB)
    expires_on: Mapped[date]
    transaction_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("user_transactions.id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[CreatedAt]
