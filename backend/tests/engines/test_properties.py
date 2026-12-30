"""Properties that must hold for any purchase, not just the worked examples."""

from decimal import Decimal
from typing import Any

from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import BaseModel

from app.core.hashing import content_hash
from app.core.money import ZERO
from app.engines.purchase.evaluate import apply_rate
from app.engines.purchase.models import MccEvidence, Mode
from app.engines.purchase.optimizer import optimise
from app.engines.rules.models import EarnRule
from app.engines.valuation.engine import Preference
from tests.engines.data import (
    GST,
    O1,
    O5,
    TODAY,
    aurora,
    boreal,
    cobalt,
    dune,
    everglade,
    purchase,
)

CARDS = [aurora(), boreal(), cobalt(), dune(), everglade()]
amounts = st.decimals(min_value=1, max_value=500_000, places=2)
mcc = st.builds(
    MccEvidence,
    mcc=st.sampled_from(["5311", "5812", "5411", "4722"]),
    confidence=st.sampled_from(["CONFIRMED", "LIKELY", "POSSIBLE"]),
)
purchases = st.builds(
    purchase,
    amounts,
    merchant_slug=st.sampled_from([None, "shopkart", "stylestreet", "freshbasket", "spice-route"]),
    category=st.sampled_from(["SMARTPHONES", "DINING", "FLIGHTS", "GROCERIES"]),
    channel=st.sampled_from(["ONLINE", "OFFLINE"]),
    txn_type=st.sampled_from(["PURCHASE", "PURCHASE", "FUEL", "WALLET_LOAD"]),
    mccs=st.lists(mcc, max_size=2).map(tuple),
    answers=st.dictionaries(st.just("FACT:SHOPKART_PLUS_MEMBER"), st.booleans()),
)
emi = st.sampled_from([{}, {"payment_mode": "NO_COST_EMI", "emi_months": 6}])
profiles = st.sampled_from(["CONSERVATIVE", "PRACTICAL", "TRAVEL"])


def run(buy, cards=CARDS, offers=(O1, O5), profile="PRACTICAL"):
    return optimise(buy, cards, offers, Preference(profile=profile), GST, TODAY)


def has_float(value: Any) -> bool:
    if isinstance(value, BaseModel):
        return any(has_float(getattr(value, name)) for name in type(value).model_fields)
    if isinstance(value, dict):
        return any(has_float(v) for v in value.values())
    if isinstance(value, list | tuple | frozenset):
        return any(has_float(v) for v in value)
    return isinstance(value, float)


@settings(max_examples=60, deadline=None)
@given(purchases, emi, profiles, st.randoms())
def test_results_are_deterministic_ordered_and_exact(buy, payment, profile, random):
    buy = buy.model_copy(update=payment)
    first = run(buy, profile=profile)
    shuffled, offers = CARDS[:], [O1, O5]
    random.shuffle(shuffled)
    random.shuffle(offers)
    assert content_hash(first) == content_hash(run(buy, shuffled, offers, profile))
    assert not has_float(first)

    ranked = {o.card_slug for o in first.options if o.modes}
    for ranking in (
        first.rankings.lowest_payable,
        first.rankings.highest_reward,
        first.rankings.lowest_effective_cost,
    ):
        assert {key.split("|")[0] for key in ranking.option_keys} == ranked
    assert {o.card_slug for o in first.options} == {c.slug for c in CARDS}


@settings(max_examples=60, deadline=None)
@given(purchases, profiles)
def test_amounts_are_never_negative_and_modes_are_ordered(buy, profile):
    for option in run(buy, profile=profile).options:
        worst, expected, best = (option.modes[m] for m in (Mode.WORST, Mode.EXPECTED, Mode.BEST))
        for result in (worst, expected, best):
            for figure in (
                result.payable,
                result.points,
                result.cashback,
                result.instant_discount,
                result.reward_value,
            ):
                assert figure >= 0
            assert result.effective_cost == result.payable + result.emi_extra - result.reward_value
        assert worst.effective_cost >= expected.effective_cost >= best.effective_cost


@settings(max_examples=60, deadline=None)
@given(amounts, amounts)
def test_more_spending_never_earns_less(first, second):
    low, high = sorted((first, second))
    for item in CARDS:
        small, large = (run(purchase(a), [item], ()).options[0].expected for a in (low, high))
        assert small.points + small.reward_value <= large.points + large.reward_value


@settings(max_examples=60, deadline=None)
@given(purchases, st.integers(0, 12_000))
def test_caps_are_never_exceeded(buy, used):
    usage = {"partner_bonus_month": used}
    result = run(buy, [aurora(usage=usage)], ()).options[0].expected
    bonus = sum((line.granted for line in result.earn_lines if line.cap_key), ZERO)
    assert 0 <= bonus <= max(5000 - used, 0)


@given(amounts, st.integers(1, 50), st.sampled_from([100, 150, 200]))
def test_block_rounding_never_beats_proportional_rounding(amount, rate, basis):
    def points(method: str) -> Decimal:
        rule = EarnRule(
            rule_key="base", description="Base", reward_unit="POINTS", rate=Decimal(rate),
            rate_basis_amount=Decimal(basis), rounding_method=method,
        )  # fmt: skip
        return apply_rate(amount, rule)

    assert points("FLOOR_BLOCKS") <= points("PRO_RATA_FLOOR") <= points("PRO_RATA_HALF_UP")


@settings(max_examples=60, deadline=None)
@given(purchases, profiles)
def test_points_are_never_valued_above_the_documents(buy, profile):
    for option in run(buy, profile=profile).options:
        result = option.expected
        if result.valuation and result.valuation.rated:
            best = max(r.gross for r in result.valuation.rated)
            assert result.points_value <= result.points * best + Decimal("0.01")
