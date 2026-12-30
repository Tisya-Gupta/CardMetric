from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.schemas.base import AmountIn, Money, Quantity, Request, Response, SafeText
from app.schemas.cards import Source

AnswerKey = Annotated[str, Field(pattern=r"^(FACT|OFFER_USED|CAP_REACHED):[A-Za-z0-9_:-]{3,160}$")]


class CapUsageIn(Request):
    card_id: UUID
    cap_key: str = Field(max_length=60)
    used: Decimal = Field(ge=0, le=1_000_000_000, decimal_places=2)


class CheckoutOfferIn(Request):
    """An offer the user saw at the shop. We calculate with it and mark it as not verified."""

    kind: Literal["INSTANT_DISCOUNT", "POSTED_CASHBACK"]
    amount: AmountIn
    card_id: UUID | None = None


class CompareRequest(Request):
    product: SafeText | None = Field(default=None, min_length=1, max_length=120)
    merchant_slug: str | None = Field(default=None, max_length=80)
    merchant_name: SafeText | None = Field(default=None, min_length=2, max_length=100)
    category: str = Field(max_length=40)
    amount: AmountIn
    purchase_date: date
    channel: Literal["ONLINE", "OFFLINE"] = "ONLINE"
    payment_mode: Literal["FULL", "NO_COST_EMI"] = "FULL"
    emi_months: Literal[3, 6, 9, 12] | None = None
    card_ids: list[UUID] | None = Field(default=None, min_length=1, max_length=10)
    cap_usage: list[CapUsageIn] = Field(default=[], max_length=20)
    checkout_offer: CheckoutOfferIn | None = None

    @model_validator(mode="after")
    def complete(self) -> "CompareRequest":
        if not self.merchant_slug and not self.merchant_name:
            raise ValueError("Choose a shop or type its name")
        if (self.payment_mode == "FULL") != (self.emi_months is None):
            raise ValueError("Choose the number of months for an EMI")
        return self


class AnswersRequest(Request):
    answers: dict[AnswerKey, bool] = Field(min_length=1, max_length=20)


class CardRef(Response):
    slug: str
    name: str
    issuer: str
    issuer_code: str
    network: str
    is_demo: bool


class AssumptionResponse(Response):
    text: str
    key: str | None
    question: str | None


class RejectedOfferResponse(Response):
    title: str
    reason: str


class OfferRef(Response):
    id: UUID
    title: str


class OptionResponse(Response):
    id: UUID
    user_card_id: UUID
    card: CardRef
    confidence: Literal["HIGH", "MEDIUM", "LOW"]
    is_uncertain: bool
    offers: list[str]
    published_offers: list[OfferRef]
    amount_payable: Money
    instant_discount: Money
    amount_after_discount: Money
    card_fees: Money
    emi_extra: Money
    points: Quantity
    points_value: Money
    points_valued_as: str | None
    cashback: Money
    store_balance: Money
    posted_offers: Money
    reward_value: Money
    effective_cost: Money
    effective_cost_low: Money
    effective_cost_high: Money
    assumptions: list[AssumptionResponse]
    notes: list[str]
    rejected_offers: list[RejectedOfferResponse]


class NotCompared(Response):
    card: CardRef
    reason: str


class RankingResponse(Response):
    option_ids: list[UUID]
    practically_equal: bool


class RankingsResponse(Response):
    lowest_payable: RankingResponse
    highest_reward: RankingResponse
    lowest_effective_cost: RankingResponse


class QuestionResponse(Response):
    key: str
    text: str
    if_answer: bool
    winner_becomes: str


class ScenarioResponse(Response):
    id: UUID
    created_at: datetime
    product: str | None
    merchant_slug: str | None
    merchant_name: str
    category: str
    category_label: str
    amount: Money
    purchase_date: date
    channel: str
    payment_mode: str
    emi_months: int | None
    options: list[OptionResponse]
    not_compared: list[NotCompared]
    rankings: RankingsResponse
    questions: list[QuestionResponse]
    verified_offers_found: int
    valuation_profile: str
    is_latest: bool


class ScenarioSummary(Response):
    id: UUID
    created_at: datetime
    product: str | None
    merchant_name: str
    category_label: str
    amount: Money
    purchase_date: date
    best_card: str | None
    best_effective_cost: Money | None
    cards_compared: int


class ScenarioPage(Response):
    items: list[ScenarioSummary]
    next_before: UUID | None


class StepResponse(Response):
    kind: str
    title: str
    detail: str
    amount: Quantity | None
    unit: Literal["INR", "POINTS"]
    source: Source | None


class ConditionResponse(Response):
    subject: str
    text: str
    result: Literal["TRUE", "FALSE", "UNKNOWN"]


class RedemptionValue(Response):
    key: str
    label: str
    net_per_point: Quantity
    gross_per_point: Quantity
    fee_per_point: Quantity
    value: Money
    is_chosen: bool
    is_upper_bound: bool
    is_estimate: bool
    availability: str
    restrictions: str
    minimum_points: Quantity | None = None
    source: Source | None = None


class ExplanationResponse(Response):
    option: OptionResponse
    scenario_id: UUID
    merchant_name: str
    amount: Money
    purchase_date: date
    summary: list[str]
    reworded_summary: str | None
    can_reword: bool
    steps: list[StepResponse]
    conditions: list[ConditionResponse]
    point_values: list[RedemptionValue]
    rules_version: int
    rules_valid_from: date
    rules_last_verified_on: date
    engine_version: str
    official_terms_url: str
    disclaimer: str


class LimitResponse(Response):
    """A monthly or yearly limit of a held card, and how much of it we think is used."""

    card_id: UUID
    card_name: str
    cap_key: str
    title: str
    limit_text: str
    limit: Quantity
    unit: Literal["POINTS", "INR"]
    used: Quantity
    period_ends_on: date | None = None


class ValuateRequest(Request):
    card_slug: str = Field(max_length=80)
    points: Decimal = Field(gt=0, le=100_000_000, decimal_places=2)
    valuation_profile: Literal["CONSERVATIVE", "PRACTICAL", "TRAVEL", "CUSTOM"] | None = None
    custom_inr_per_point: Decimal | None = Field(default=None, ge=Decimal("0.01"), le=10, decimal_places=4)

    @model_validator(mode="after")
    def custom_needs_value(self) -> "ValuateRequest":
        if self.valuation_profile == "CUSTOM" and self.custom_inr_per_point is None:
            raise ValueError("Enter a value per point")
        return self


class ValuationResponse(Response):
    card: CardRef
    points: Quantity
    profile: str
    value: Money
    per_point: Quantity
    valued_as: str | None
    lowest: Money
    highest: Money
    notes: list[str]
    options: list[RedemptionValue]
    points_expiry_months: int | None
    rules_last_verified_on: date
