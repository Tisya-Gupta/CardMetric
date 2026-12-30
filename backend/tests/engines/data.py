"""Builds engine inputs from the fictional demo cards, without a database."""

from copy import deepcopy
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid5

from app.cli import demo_data as demo
from app.cli.seed import QUOTED
from app.engines.purchase.models import CapUsage, CardInput, MccEvidence, Mode, ModeResult, Offer, Purchase
from app.engines.purchase.optimizer import optimise
from app.engines.rules.models import RuleContent, RuleSet
from app.engines.valuation.engine import Preference

NAMESPACE = UUID("00000000-0000-0000-0000-00000000c0de")
GST = Decimal("0.18")
TODAY = date(2026, 12, 2)
D = Decimal


def content(terms: dict[str, Any]) -> RuleContent:
    terms = deepcopy(terms)
    for group in QUOTED:
        for item in terms.get(group, []):
            item.pop("quote", None)
    return RuleContent.model_validate(terms)


def card(
    slug: str, terms: dict[str, Any] | RuleContent, *, issuer: str = "", usage: dict[str, Any] | None = None,
    verified: date = TODAY,
) -> CardInput:  # fmt: skip
    rules = terms if isinstance(terms, RuleContent) else content(terms)
    return CardInput(
        slug=slug, name=slug.title(), issuer=issuer or slug.upper(), network="VISA",
        cap_usage={k: CapUsage(used=D(v), confirmed=True) for k, v in (usage or {}).items()},
        rules=RuleSet(
            version_id=uuid5(NAMESPACE, slug), version_number=1, valid_from=date(2025, 4, 1), valid_to=None,
            content_hash="0" * 64, last_verified_on=verified, content=rules,
        ),
    )  # fmt: skip


def aurora(**extra: Any) -> CardInput:
    return card("aurora", demo.aurora("5", "200"), **extra)


def boreal(**extra: Any) -> CardInput:
    return card("boreal", demo.BOREAL, **extra)


def cobalt(**extra: Any) -> CardInput:
    return card("cobalt", demo.COBALT, **extra)


def dune(**extra: Any) -> CardInput:
    return card("dune", demo.DUNE, **extra)


def everglade(**extra: Any) -> CardInput:
    return card("everglade", demo.EVERGLADE, **extra)


def purchase(amount: str | int, **extra: Any) -> Purchase:
    values: dict[str, Any] = {
        "amount": D(amount), "purchase_date": TODAY, "merchant_slug": "shopkart", "category": "SMARTPHONES",
        "channel": "ONLINE", "mccs": (MccEvidence(mcc="5311", confidence="LIKELY"),),
    }  # fmt: skip
    return Purchase(**(values | extra))


def offer(name: str, value: str, **extra: Any) -> Offer:
    values: dict[str, Any] = {
        "id": uuid5(NAMESPACE, name), "title": name, "offer_type": "INSTANT_DISCOUNT", "value_type": "FLAT",
        "value": D(value),
    }  # fmt: skip
    return Offer.model_validate(values | extra)


# The worked example of the architecture document: ₹5,000 off smartphones, full payment, once per card.
O1 = offer(
    "Phone offer", "5000", once_per_card=True,
    conditions=[
        {"type": "ISSUER_IN", "issuers": ["AURORA"]},
        {"type": "PAYMENT_MODE_IN", "modes": ["FULL"]},
        {"type": "CATEGORY_IN", "categories": ["SMARTPHONES"]},
        {"type": "AMOUNT_AT_LEAST", "amount": "50000"},
    ],
)  # fmt: skip
O5 = offer(
    "Cashback offer", "5", offer_type="POSTED_CASHBACK", value_type="PERCENT", max_benefit=D(2000),
    conditions=[{"type": "ISSUER_IN", "issuers": ["AURORA"]}],
)  # fmt: skip


def compare(buy: Purchase, *cards: CardInput, offers: tuple[Offer, ...] = (), profile: str = "PRACTICAL"):
    return optimise(buy, cards, offers, Preference(profile=profile), GST, TODAY)


def only(
    buy: Purchase, item: CardInput, *, offers: tuple[Offer, ...] = (), mode: Mode = Mode.EXPECTED
) -> ModeResult:
    """The result of a single card's cheapest option."""
    outcome = compare(buy, item, offers=offers)
    key = outcome.rankings.lowest_effective_cost.option_keys[0]
    return next(o for o in outcome.options if o.key == key).modes[mode]
