from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BeforeValidator, Field

from app.schemas.base import Money, Quantity, Request, Response
from app.schemas.purchases import CardRef

# Query values arrive as text.
Months = Annotated[Literal[3, 6, 12], BeforeValidator(int)]
MonthlyAmount = Annotated[Decimal, Field(ge=0, le=10_000_000, max_digits=10, decimal_places=2)]


class SpendProfileRequest(Request):
    """Replaces the whole profile. A category that is left out, or 0, counts as not entered."""

    amounts: dict[str, MonthlyAmount] = Field(max_length=60)


class ProfileCategory(Response):
    category: str
    label: str
    group: str
    group_label: str
    monthly_amount: Money | None


class SpendProfileResponse(Response):
    categories: list[ProfileCategory]
    total: Money


class Basis(Response):
    """What the conclusions rest on. Always shown next to them."""

    from_date: date
    to_date: date
    months: int
    recorded_purchases: int
    recorded_amount: Money
    declared_amount: Money
    sufficiency: Literal["NONE", "LOW", "MEDIUM", "HIGH"]
    notice: str


class CardReturn(Response):
    card: CardRef
    value: Money
    percent: Quantity


class CategoryInsight(Response):
    category: str
    label: str
    amount: Money
    recorded_purchases: int
    on_best_card: int
    returns: list[CardReturn]  # best first


class CardUsage(Response):
    card: CardRef
    purchases: int
    amount: Money
    share: Quantity


class Overlap(Response):
    cards: list[CardRef]
    categories: list[str]


class MissedOpportunity(Response):
    transaction_id: UUID
    merchant_name: str
    product: str | None
    transaction_date: date
    amount: Money
    card: CardRef
    value: Money
    better_card: CardRef
    better_value: Money
    extra: Money


class Missed(Response):
    total: Money
    count: int
    compared: int
    not_compared: int
    items: list[MissedOpportunity]


class InsightsResponse(Response):
    basis: Basis
    cards_held: int
    cards_without_rules: list[CardRef]
    categories: list[CategoryInsight]
    usage: list[CardUsage]
    overlaps: list[Overlap]
    missed: Missed | None


class SpendGroup(Response):
    group: str
    label: str
    recorded_amount: Money
    declared_amount: Money
    amount: Money
    share: Quantity
    recorded_purchases: int


class SpendingAnalysisResponse(Response):
    basis: Basis
    total: Money
    groups: list[SpendGroup]
