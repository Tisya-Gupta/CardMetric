import inspect
from decimal import Decimal

import pytest

from app.engines.portfolio import engine
from app.engines.portfolio.models import Context, Spend
from app.engines.portfolio.typical import TYPICAL
from app.engines.purchase.models import MccEvidence
from app.engines.valuation.engine import Preference
from tests.engines.data import GST, TODAY, aurora, boreal, cobalt, dune, everglade

CONTEXT = Context(day=TODAY, gst=GST)
D = Decimal


def monthly(category: str, amount: int, *, months: int = 12, shop: str | None = None) -> list[Spend]:
    mcc, channel = TYPICAL[category]
    evidence = (MccEvidence(mcc=mcc, confidence="LIKELY"),)
    return [
        Spend(category=category, txn_type="PURCHASE", amount=D(amount), month=month, channel=channel,
              merchant_slug=shop, mccs=evidence)
        for month in range(months)
    ]  # fmt: skip


def advise(spends, held, candidates):
    return engine.advise(spends, held, candidates, CONTEXT, Preference(), {})


def test_limits_start_again_every_month():
    # 10% of ₹12,000 is limited to ₹1,000; the remaining ₹2,000 earns 1%.
    values = [
        a.value for a in engine.replay_best(monthly("DINING", 12000), [dune()], CONTEXT, Preference(), {})
    ]
    assert values == [D(1020)] * 12


def test_spending_moves_to_the_second_card_once_the_limit_is_used():
    spends = sorted(monthly("DINING", 10000, months=2) * 2, key=lambda s: s.month)
    chosen = engine.replay_best(spends, [boreal(), dune()], CONTEXT, Preference(), {})
    assert [a.card_slug for a in chosen] == ["dune", "dune", "dune", "dune"]
    assert [a.value for a in chosen] == [1000, 100, 1000, 100]


def test_coverage_ranks_held_cards_per_category():
    spends = monthly("DINING", 5000) + monthly("FLIGHTS", 10000)
    found = {c.category: c for c in engine.coverage(spends, [dune(), everglade()], CONTEXT, Preference(), {})}
    assert found["DINING"].returns[0].card_slug == "dune" and found["DINING"].returns[0].percent == 10
    # 6 points per ₹100 at ₹0.20 each.
    flights = {r.card_slug: r.percent for r in found["FLIGHTS"].returns}
    assert flights == {"everglade": D("1.20"), "dune": 1}


def test_overlap_needs_nearly_equal_returns():
    spends = monthly("ELECTRONICS", 10000)
    found = engine.coverage(spends, [boreal(), cobalt(), dune()], CONTEXT, Preference(), {})
    assert engine.overlaps(found) == {("cobalt", "dune"): ["ELECTRONICS"]}


def test_fee_is_waived_only_by_spending_on_the_new_card():
    assert engine.yearly_fees(dune(), D(199999), GST).annual == D("1178.82")
    waived = engine.yearly_fees(dune(), D(200000), GST)
    assert (waived.annual, waived.is_waived) == (0, True)
    assert engine.yearly_fees(cobalt(), D(0), GST).is_waived is False


def test_suggests_a_card_that_pays_for_itself():
    advice = advise(monthly("DINING", 10000), [aurora()], [dune(), boreal()])
    assert advice.outcome == "RECOMMENDED" and advice.best.card_slug == "dune"
    best = advice.best
    # ₹1,000 a month on Dune, against 250 points at ₹0.326636 each on Aurora.
    assert best.earned == 12000 and best.given_up == 12 * D("81.66")
    assert best.gain == best.earned - best.given_up
    assert best.net == best.gain - D("1178.82")
    assert best.categories[0].before_card == "aurora"


def test_cards_that_fit_already_need_no_addition():
    advice = advise(monthly("DINING", 10000), [dune()], [aurora(), boreal(), everglade()])
    assert advice.outcome == "NO_CHANGE" and advice.best.net < 0
    small = advise(monthly("DINING", 1500), [aurora()], [dune()])
    assert small.outcome == "NO_CHANGE" and 0 < small.best.net < engine.MIN_NET_GAIN
    assert advise(monthly("DINING", 1500), [aurora()], []).best is None


def test_threshold_grows_with_spending():
    advice = advise(monthly("ELECTRONICS", 100000), [aurora()], [cobalt()])
    assert advice.threshold == D(6000)


def test_advice_takes_no_commercial_input():
    names = set(inspect.signature(engine.advise).parameters)
    assert names == {"spends", "held", "candidates", "context", "preference", "answers"}


@pytest.mark.parametrize("build", [aurora, boreal, cobalt, dune, everglade])
def test_one_more_card_never_reduces_rewards_per_purchase_without_limits(build):
    spends = monthly("FASHION", 2000, months=1)
    before = engine.replay_best(spends, [aurora()], CONTEXT, Preference(), {})
    after = engine.replay_best(spends, [aurora(), build()], CONTEXT, Preference(), {})
    assert after[0].value >= before[0].value


def test_missed_opportunities_follow_the_card_really_used():
    spends = monthly("DINING", 6000, months=1) * 3
    cards = [aurora(), dune()]
    items = [(s, slug, cards) for s, slug in zip(spends, ["dune", "dune", "aurora"], strict=True)]
    first, second, third = engine.compare_used(items, CONTEXT, Preference(), {})
    assert (first.value, first.better_card) == (600, None)
    # ₹400 of the monthly ₹1,000 was left, and the remaining ₹2,000 earned 1%.
    assert second.value == 420 and second.better_card is None
    # Dune has nothing left of its limit, and 1% is ₹60 against 150 points at ₹0.326636.
    assert (third.value, third.better_card) == (D("49.00"), "dune") and third.extra == 11
    assert engine.compare_used([(spends[0], "gone", cards)], CONTEXT, Preference(), {}) == [None]


@pytest.mark.parametrize(
    ("recorded", "declared", "level"),
    [(4, False, "NONE"), (5, False, "LOW"), (20, False, "MEDIUM"), (0, True, "MEDIUM"), (20, True, "HIGH")],
)
def test_sufficiency(recorded, declared, level):
    assert engine.sufficiency(recorded, declared) == level
