from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.core.money import ZERO
from app.engines.rules.models import (
    Channel,
    Condition,
    Frozen,
    PaymentMode,
    RuleSet,
    TxnType,
)
from app.engines.valuation.engine import Valuation

ENGINE_VERSION = "1.0"


class Mode(StrEnum):
    """How unknown facts are treated. EXPECTED is what we show; the other two give the range."""

    EXPECTED = "EXPECTED"  # best evidence; what remains unknown counts against the user
    WORST = "WORST"
    BEST = "BEST"


class Tri(StrEnum):
    TRUE = "TRUE"
    FALSE = "FALSE"
    UNKNOWN = "UNKNOWN"


class MccEvidence(Frozen):
    mcc: str
    confidence: Literal["CONFIRMED", "LIKELY", "POSSIBLE"]


class Purchase(Frozen):
    amount: Decimal  # price before any discount
    purchase_date: date  # Indian calendar date
    merchant_slug: str | None
    category: str
    channel: Channel
    txn_type: TxnType = "PURCHASE"
    payment_mode: PaymentMode = "FULL"
    emi_months: int | None = None
    mccs: tuple[MccEvidence, ...] = ()
    # Known answers, keyed like the questions we ask: FACT:…, OFFER_USED:…, CAP_REACHED:…
    answers: Mapping[str, bool] = Field(default_factory=dict)


class CapUsage(Frozen):
    used: Decimal
    confirmed: bool  # False when we only know about purchases recorded in CardMetric


class CardInput(Frozen):
    slug: str
    name: str
    issuer: str
    network: str
    rules: RuleSet | None
    cap_usage: Mapping[str, CapUsage] = Field(default_factory=dict)


class Offer(Frozen):
    id: UUID
    title: str
    offer_type: Literal["INSTANT_DISCOUNT", "POSTED_CASHBACK"]
    value_type: Literal["FLAT", "PERCENT"]
    value: Decimal
    max_benefit: Decimal | None = None
    conditions: tuple[Condition, ...] = ()
    once_per_card: bool = False
    card_rewards_policy: Literal["REWARDS_ON_NET", "REWARDS_ON_GROSS", "NO_CARD_REWARDS"] = "REWARDS_ON_NET"
    stackable_with: frozenset[UUID] = frozenset()
    origin: Literal["PUBLISHED", "USER"] = "PUBLISHED"
    citation_id: UUID | None = None


class Step(Frozen):
    """One line of the calculation, in order. Every number shown to the user comes from a step."""

    kind: Literal[
        "PRICE", "DISCOUNT", "FEE", "PAYABLE", "EMI_COST", "EXCLUSION", "EARN", "SKIPPED", "POSTED",
        "VALUATION", "EFFECTIVE",
    ]  # fmt: skip
    title: str
    detail: str = ""
    amount: Decimal | None = None
    unit: Literal["INR", "POINTS"] = "INR"
    rule_key: str | None = None
    citation_id: UUID | None = None


class ConditionCheck(Frozen):
    subject: str
    text: str
    result: Tri


class Assumption(Frozen):
    code: Literal[
        "FACT_UNKNOWN", "MCC_UNCERTAIN", "OFFER_ASSUMED_UNUSED", "CAP_USAGE_ASSUMED",
        "STACKING_NOT_CONFIRMED", "USER_OFFER",
    ]  # fmt: skip
    text: str
    key: str | None = None  # set when the user can answer it
    question: str | None = None


class EarnLine(Frozen):
    rule_key: str
    unit: str
    base: Decimal
    raw: Decimal
    granted: Decimal
    cap_key: str | None = None
    # What counts towards the cap: rewards, or rupees spent for spending caps.
    cap_consumed: Decimal = ZERO


class ModeResult(Frozen):
    payable: Decimal
    instant_discount: Decimal
    fees_at_payment: Decimal
    emi_extra: Decimal
    charged: Decimal
    points: Decimal
    cashback: Decimal
    merchant_balance: Decimal
    posted_offers: Decimal
    points_value: Decimal
    reward_value: Decimal
    effective_cost: Decimal
    valuation: Valuation | None
    earn_lines: tuple[EarnLine, ...]
    steps: tuple[Step, ...]
    checks: tuple[ConditionCheck, ...]
    assumptions: tuple[Assumption, ...]


Confidence = Literal["HIGH", "MEDIUM", "LOW"]
Status = Literal["ELIGIBLE", "UNCERTAIN", "UNSUPPORTED", "INELIGIBLE"]


class RejectedOffer(Frozen):
    title: str
    reason: str


class Option(Frozen):
    """One card with one compatible set of offers."""

    key: str
    card_slug: str
    status: Status
    reason: str | None = None
    offer_ids: tuple[UUID, ...] = ()
    offer_titles: tuple[str, ...] = ()
    confidence: Confidence = "LOW"
    modes: Mapping[Mode, ModeResult] = Field(default_factory=dict)
    assumptions: tuple[Assumption, ...] = ()
    notes: tuple[str, ...] = ()
    rejected_offers: tuple[RejectedOffer, ...] = ()

    @property
    def expected(self) -> ModeResult:
        return self.modes[Mode.EXPECTED]


class Ranking(Frozen):
    option_keys: tuple[str, ...]
    practically_equal: bool = False


class Rankings(Frozen):
    lowest_payable: Ranking
    highest_reward: Ranking
    lowest_effective_cost: Ranking


class Question(Frozen):
    """An unanswered fact that would change the cheapest card."""

    key: str
    text: str
    card_slug: str
    if_answer: bool
    winner_becomes: str


class Outcome(Frozen):
    options: tuple[Option, ...]
    rankings: Rankings
    questions: tuple[Question, ...]
