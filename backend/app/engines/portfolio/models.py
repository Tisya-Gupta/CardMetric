from datetime import date
from decimal import Decimal
from typing import Literal

from app.engines.purchase.models import MccEvidence
from app.engines.rules.models import Channel, Frozen, PaymentMode, TxnType


class Spend(Frozen):
    """One purchase to replay: a recorded one, or a typical one made from declared monthly spending."""

    category: str
    txn_type: TxnType
    amount: Decimal
    month: int  # months since year 0, so that limits start again in a new month
    channel: Channel
    merchant_slug: str | None = None
    mccs: tuple[MccEvidence, ...] = ()
    payment_mode: PaymentMode = "FULL"
    emi_months: int | None = None
    day: date | None = None  # known for recorded purchases only


class Assignment(Frozen):
    """The card that returns most for one purchase, given what earlier purchases used of its limits."""

    card_slug: str | None
    value: Decimal


class Used(Frozen):
    """A recorded purchase with what the card used returned, and the best other held card."""

    value: Decimal
    better_card: str | None
    better_value: Decimal

    @property
    def extra(self) -> Decimal:
        return self.better_value - self.value


class CategoryReturn(Frozen):
    card_slug: str
    value: Decimal
    percent: Decimal


class Coverage(Frozen):
    category: str
    amount: Decimal
    returns: tuple[CategoryReturn, ...]  # best first


class Fees(Frozen):
    """Yearly cost of a card, GST included. The annual fee is 0 when the replayed spending waives it."""

    annual: Decimal
    joining: Decimal
    is_waived: bool = False

    @property
    def total(self) -> Decimal:
        return self.annual + self.joining


class CategoryChange(Frozen):
    category: str
    amount: Decimal
    moved: Decimal  # spending that would move to the new card
    before_card: str | None
    before: Decimal
    after: Decimal


class Simulation(Frozen):
    """What would change in a year with one more card."""

    card_slug: str
    earned: Decimal  # on the new card
    given_up: Decimal  # what the same purchases earn on the cards already held
    gain: Decimal
    moved: Decimal
    fees: Fees
    net: Decimal
    categories: tuple[CategoryChange, ...]


Sufficiency = Literal["NONE", "LOW", "MEDIUM", "HIGH"]


class Advice(Frozen):
    outcome: Literal["RECOMMENDED", "NO_CHANGE"]
    yearly_spend: Decimal
    current_value: Decimal
    threshold: Decimal
    best: Simulation | None
    tested: tuple[Simulation, ...]


class Context(Frozen):
    day: date
    gst: Decimal
