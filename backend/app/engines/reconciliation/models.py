from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import Field

from app.core.money import ZERO
from app.engines.purchase.models import CardInput, Mode, ModeResult, Offer, Purchase
from app.engines.rules.models import Frozen, RewardUnit, RuleSet
from app.engines.valuation.engine import Preference

Status = Literal[
    "AWAITING_REWARDS", "MATCHED", "EXPLAINED_DIFFERENCE", "NEEDS_INVESTIGATION",
    "INSUFFICIENT_INFORMATION", "INVALIDATED_BY_REFUND",
]  # fmt: skip
Reply = Literal["YES", "NO", "NOT_SURE"]


class Bought(Frozen):
    """A real purchase, as the engine sees it. The purchase amount is the price before the discount."""

    purchase: Purchase
    card: CardInput
    offers: tuple[Offer, ...] = ()
    refunded: Decimal = ZERO
    preference: Preference = Preference()
    gst: Decimal  # fraction


class Component(Frozen):
    """What one earning rule should give, and until when it may be posted."""

    rule_key: str
    title: str
    expected: Decimal
    worst: Decimal
    best: Decimal
    post_by: date
    cap_key: str | None = None
    cap_consumed: Decimal = ZERO


class Prediction(Frozen):
    unit: RewardUnit
    expected: Decimal
    worst: Decimal
    best: Decimal
    components: tuple[Component, ...]
    post_by: date
    value: Decimal  # rupee value of the expected rewards, by the user's own valuation
    inputs: Bought
    modes: Mapping[Mode, ModeResult]

    @property
    def result(self) -> ModeResult:
        return self.modes[Mode.EXPECTED]


class NextRules(Frozen):
    """Another published rule set that may have applied instead, and what to ask to find out."""

    code: Literal["RULE_VERSION_BOUNDARY", "WRONG_VARIANT"]
    key: str
    question: str
    explanation: str
    rules: RuleSet
    card_slug: str
    network: str


class Hypothesis(Frozen):
    """One changed assumption, worked out with the same rules."""

    code: str
    title: str
    value: Decimal | None  # None when the assumption cannot lead to any fixed number
    fits: bool
    premise: Literal["CONFIRMED", "ASKABLE", "UNKNOWABLE", "REFUTED"]
    explanation: str
    key: str | None = None
    question: str | None = None


class Question(Frozen):
    key: str
    text: str


class Reconciliation(Frozen):
    status: Status
    causes: tuple[str, ...] = ()
    confidence: Literal["CONFIRMED", "PROBABLE", "NONE"] = "NONE"
    expected: Decimal = ZERO
    actual: Decimal | None = None
    difference: Decimal | None = None
    tolerance: Decimal = ZERO
    headline: str
    explanations: tuple[str, ...] = ()
    checked: tuple[str, ...] = ()
    missing: tuple[str, ...] = ()
    questions: tuple[Question, ...] = ()
    hypotheses: tuple[Hypothesis, ...] = Field(default=())
    ask_bank: bool = False
