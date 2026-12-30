from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.schemas.base import Money, Request, Response, SafeText
from app.schemas.purchases import CardRef

InsightStatus = Literal["NEW", "SAVED", "DISMISSED", "OUTDATED"]


class InsightSummary(Response):
    id: UUID
    kind: Literal["ADD_CARD", "NO_CHANGE"]
    status: InsightStatus
    title: str
    text: str
    card: CardRef | None
    net_benefit: Money | None
    confidence: Literal["LOW", "MEDIUM", "HIGH"]
    created_at: datetime


class InsightList(Response):
    items: list[InsightSummary]
    dismissed: int


class AnalysisResponse(Response):
    """Either a new insight, or the reason why there is none."""

    insight: InsightSummary | None
    message: str | None = None
    needs: Literal["CARDS", "SPENDING"] | None = None


class CategoryComparison(Response):
    category: str
    label: str
    amount: Money
    moved: Money
    current_card: CardRef | None
    before: Money
    after: Money
    extra: Money


class FeeBreakdown(Response):
    annual: Money
    joining: Money
    is_waived: bool
    total: Money


class TestedCard(Response):
    card: CardRef
    gain: Money
    fees: Money
    net: Money


class OfficialLinks(Response):
    product_url: str
    terms_url: str | None


class InsightResponse(InsightSummary):
    reason: str
    basis_notice: str
    yearly_spend: Money
    current_value: Money
    threshold: Money
    earned: Money | None
    given_up: Money | None
    # The change on spending that stays on the present cards, because their limits are freed.
    elsewhere: Money | None
    gain: Money | None
    fees: FeeBreakdown | None
    net_after_first_year: Money | None
    categories: list[CategoryComparison]
    conditions: list[str]
    other_cards: list[TestedCard]
    links: OfficialLinks | None
    rules_last_verified_on: date | None
    is_held: bool
    dismiss_reason: str | None
    hidden_until: date | None


class FeedbackRequest(Request):
    status: Literal["SAVED", "DISMISSED"]
    reason: SafeText | None = Field(default=None, min_length=1, max_length=200)
