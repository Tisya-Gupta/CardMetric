from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.schemas.base import Money, Quantity, Request, Response, SafeText


class Verification(Response):
    state: Literal["VERIFIED", "STALE", "NOT_VERIFIED"]
    last_verified_on: date | None = None
    days_since_verified: int | None = None
    version_number: int | None = None
    valid_from: date | None = None


class CardSummary(Response):
    slug: str
    name: str
    issuer: str
    issuer_code: str
    network: str
    summary: str
    is_demo: bool
    status: str
    verification: Verification


class CatalogueItem(CardSummary):
    held_card_id: UUID | None


class IssuerResponse(Response):
    name: str
    short_code: str


class CatalogueResponse(Response):
    items: list[CatalogueItem]
    issuers: list[IssuerResponse]


class Source(Response):
    title: str
    url: str
    page: int
    quote: str
    retrieved_on: date


class Term(Response):
    key: str
    description: str
    conditions: list[str]
    source: Source | None


class EarningTerm(Term):
    rate: str
    cap: str | None
    minimum: Money | None


class RedemptionTerm(Response):
    key: str
    label: str
    inr_per_point: Quantity | None
    is_upper_bound: bool
    availability: str
    restrictions: str
    source: Source | None


class CardTerms(Response):
    earning: list[EarningTerm]
    exclusions: list[Term]
    fees: list[Term]
    redemptions: list[RedemptionTerm]
    not_modelled: list[str]
    points_expiry_months: int | None


class VersionSummary(Response):
    version_number: int
    valid_from: date | None
    valid_to: date | None
    change_summary: str


class CardDetails(CatalogueItem):
    official_product_url: str
    official_terms_url: str | None
    terms: CardTerms | None
    history: list[VersionSummary]


class UserCardResponse(Response):
    id: UUID
    nickname: str | None
    statement_day: int | None
    card: CardSummary


class AddCardRequest(Request):
    card_slug: str = Field(max_length=80)
    nickname: SafeText | None = Field(default=None, min_length=1, max_length=40)
    statement_day: int | None = Field(default=None, ge=1, le=31)


class UpdateCardRequest(Request):
    nickname: SafeText | None = Field(default=None, min_length=1, max_length=40)
    statement_day: int | None = Field(default=None, ge=1, le=31)
