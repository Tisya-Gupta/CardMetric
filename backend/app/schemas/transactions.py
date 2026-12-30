from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.schemas.base import AmountIn, Money, Quantity, Request, Response, SafeText
from app.schemas.purchases import AssumptionResponse, CardRef, StepResponse

Mcc = Annotated[str, Field(pattern=r"^\d{4}$")]
Reply = Literal["YES", "NO", "NOT_SURE"]
ReplyKey = Annotated[
    str,
    Field(
        pattern=r"^(EMI_CONVERTED|REFUNDED|EXCLUDED_TYPE|(FACT|CAP_REACHED|POSTED_FROM|VARIANT):[A-Za-z0-9_-]{2,100})$"
    ),
]
Group = Literal["NEEDS_ANSWER", "ASK_BANK", "OVERDUE", "AWAITING", "CHECKED", "NOT_COVERED"]


class TransactionFields(Request):
    user_card_id: UUID
    product: SafeText | None = Field(default=None, min_length=1, max_length=120)
    merchant_slug: str | None = Field(default=None, max_length=80)
    merchant_name: SafeText | None = Field(default=None, min_length=2, max_length=100)
    category: str = Field(max_length=40)
    transaction_date: date
    amount_charged: AmountIn
    original_price: AmountIn | None = None
    channel: Literal["ONLINE", "OFFLINE"] = "ONLINE"
    payment_mode: Literal["FULL", "NO_COST_EMI"] = "FULL"
    emi_months: Literal[3, 6, 9, 12] | None = None
    reported_mcc: Mcc | None = None
    note: SafeText | None = Field(default=None, max_length=500)
    offer_ids: list[UUID] = Field(default=[], max_length=5)

    @model_validator(mode="after")
    def complete(self) -> "TransactionFields":
        if not self.merchant_slug and not self.merchant_name:
            raise ValueError("Choose a shop or type its name")
        if (self.payment_mode == "FULL") != (self.emi_months is None):
            raise ValueError("Choose the number of months for an EMI")
        return self


class RecordRequest(TransactionFields):
    client_key: UUID = Field(description="Made once per form. Sending it again returns the saved purchase")
    scenario_id: UUID | None = None


class AdjustmentRequest(Request):
    adjustment_type: Literal["REFUND", "REVERSAL", "CHARGEBACK"] = "REFUND"
    amount: Decimal = Field(gt=0, le=10_000_000, decimal_places=2)
    adjustment_date: date


class ActualRewardRequest(Request):
    quantity: Decimal = Field(ge=-1_000_000, le=1_000_000, decimal_places=2)
    unit: Literal["POINTS", "CASHBACK_INR", "MERCHANT_BALANCE_INR"]
    credited_on: date
    unchanged: bool = Field(default=False, description="The user confirms: no refund and no EMI conversion")
    reported_mcc: Mcc | None = None
    is_separate: bool = Field(default=False, description="Save although the same entry already exists")


class RepliesRequest(Request):
    answers: dict[ReplyKey, Reply] = Field(min_length=1, max_length=10)


class RecheckRequest(Request):
    transaction_id: UUID


class ComponentResponse(Response):
    title: str
    expected: Quantity
    worst: Quantity
    best: Quantity
    post_by: date


class PredictionResponse(Response):
    unit: str
    expected: Quantity
    worst: Quantity
    best: Quantity
    value: Money
    post_by: date
    components: list[ComponentResponse]
    steps: list[StepResponse]
    assumptions: list[AssumptionResponse]
    offer_credits: Money
    rules_version: int
    rules_valid_from: date
    rules_last_verified_on: date
    official_terms_url: str


class PredictionEntry(Response):
    created_at: datetime
    kind: str
    label: str
    expected: Quantity
    unit: str
    is_current: bool


class ActualRewardResponse(Response):
    id: UUID
    quantity: Quantity
    unit: str
    credited_on: date


class AdjustmentResponse(Response):
    id: UUID
    adjustment_type: str
    amount: Money
    adjustment_date: date


class QuestionItem(Response):
    key: str
    text: str
    reply: Reply | None


class ReportResponse(Response):
    id: UUID
    transaction_id: UUID
    created_at: datetime
    status: str
    group: Group
    is_overdue: bool
    confidence: str
    causes: list[str]
    unit: str
    headline: str
    expected: Quantity | None
    actual: Quantity | None
    difference: Quantity | None
    explanations: list[str]
    checked: list[str]
    missing: list[str]
    questions: list[QuestionItem]
    bank_message: str | None


class ReportEntry(Response):
    id: UUID
    created_at: datetime
    status: str
    headline: str


class ComparisonLink(Response):
    scenario_id: UUID
    recommended_card: str | None
    notes: list[str]


class TransactionSummary(Response):
    id: UUID
    transaction_date: date
    merchant_name: str
    product: str | None
    category_label: str
    card: CardRef
    card_name: str
    amount_charged: Money
    unit: str | None
    expected: Quantity | None
    actual: Quantity | None
    post_by: date | None
    status: str
    group: Group


class TransactionPage(Response):
    items: list[TransactionSummary]
    next_before: UUID | None


class OfferChoice(Response):
    id: UUID
    title: str
    kind: str


class TransactionResponse(TransactionSummary):
    created_at: datetime
    user_card_id: UUID
    card_is_active: bool
    merchant_slug: str | None
    category: str
    original_price: Money | None
    channel: str
    payment_mode: str
    emi_months: int | None
    reported_mcc: str | None
    note: str | None
    offers: list[OfferChoice]
    refunded: Money
    refundable: Money
    prediction: PredictionResponse | None
    prediction_history: list[PredictionEntry]
    actual_rewards: list[ActualRewardResponse]
    adjustments: list[AdjustmentResponse]
    report: ReportResponse
    report_history: list[ReportEntry]
    comparison: ComparisonLink | None


class GroupResponse(Response):
    key: Group
    count: int
    items: list[TransactionSummary]


class AuditResponse(Response):
    total: int
    groups: list[GroupResponse]
