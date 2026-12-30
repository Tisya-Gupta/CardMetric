"""Financial scenarios with hand-calculated results (docs/architecture/14-testing.md, F1 to F21)."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.cli import demo_data as demo
from app.core.timeutil import ist_date
from app.engines.purchase.models import CapUsage, MccEvidence, Mode
from tests.engines.data import (
    O1,
    O5,
    D,
    aurora,
    boreal,
    card,
    cobalt,
    compare,
    content,
    dune,
    everglade,
    offer,
    only,
    purchase,
)


@pytest.mark.parametrize(("amount", "points"), [("199", 0), ("200", 5), ("145000", 3625), ("150000", 3750)])
def test_base_points_count_full_blocks(amount: str, points: int):
    assert only(purchase(amount), aurora()).points == points


def test_partner_bonus_and_cap_headroom():
    buy = purchase(3200, merchant_slug="stylestreet", category="FASHION")
    assert only(buy, aurora(usage={"partner_bonus_month": 0})).points == 400
    nearly_full = only(buy, aurora(usage={"partner_bonus_month": 4830}))
    assert nearly_full.points == 250
    assert [line.granted for line in nearly_full.earn_lines] == [80, 170]
    assert only(buy, aurora(usage={"partner_bonus_month": 5000})).points == 80
    # Over-reported usage never turns into a negative reward.
    assert only(buy, aurora(usage={"partner_bonus_month": 9000})).points == 80


def test_accelerated_points_and_both_readings_of_the_cap():
    buy = purchase(150000)
    assert only(buy, boreal()).points == 7500
    assert only(buy, boreal()).points_value == D("1875.00")
    assert only(purchase(250000), boreal()).points == 12500
    # The other reading: the cap covers all 5X points, and the rest of the amount earns the base rate.
    total = content(demo.BOREAL).model_dump()
    base, _, online = total["earn_rules"]
    online |= {"rate": D(5), "rate_semantics": "TOTAL"}
    base |= {"exclusive_group": "accelerated"}
    total["earn_rules"] = (base, online)
    other = card("boreal", content(demo.BOREAL).model_validate(total))
    assert only(purchase(250000), other).points == 10500


def test_partner_rate_beats_the_general_online_rate():
    partner = purchase(10000, merchant_slug="freshbasket", category="GROCERIES")
    assert only(partner, boreal()).points == 1000
    assert only(purchase(10000), boreal()).points == 500
    assert only(purchase(10000, channel="OFFLINE"), boreal()).points == 100


@pytest.mark.parametrize("kind", ["FUEL", "RENT", "WALLET_LOAD"])
@pytest.mark.parametrize("build", [aurora, boreal, cobalt, dune, everglade])
def test_excluded_spends_earn_nothing(build, kind: str):
    result = only(purchase(3000, category=kind, txn_type=kind), build())
    assert result.reward_value == 0
    assert any(step.kind == "EXCLUSION" for step in result.steps)


def test_membership_true_false_and_unknown():
    buy = purchase(150000)
    member = buy.model_copy(update={"answers": {"FACT:SHOPKART_PLUS_MEMBER": True}})
    other = buy.model_copy(update={"answers": {"FACT:SHOPKART_PLUS_MEMBER": False}})
    assert only(member, cobalt()).reward_value == 7500
    assert only(other, cobalt()).reward_value == 4500
    unknown = {mode: only(buy, cobalt(), mode=mode).reward_value for mode in Mode}
    assert unknown == {Mode.EXPECTED: 4500, Mode.WORST: 4500, Mode.BEST: 7500}


def test_no_rewards_on_emi():
    buy = purchase(150000, payment_mode="NO_COST_EMI", emi_months=6)
    assert only(buy, cobalt()).reward_value == 0


def test_offer_minimum_uses_the_price_before_the_discount():
    below = only(purchase(49999), aurora(), offers=(O1,))
    assert (below.instant_discount, below.points) == (0, 1245)
    at_minimum = only(purchase(50000), aurora(), offers=(O1,))
    assert (at_minimum.charged, at_minimum.points) == (45000, 1125)


def test_offers_are_not_combined_without_confirmation():
    outcome = compare(purchase(150000), aurora(), offers=(O1, O5))
    sets = {frozenset(o.offer_titles) for o in outcome.options}
    assert frozenset({O1.title, O5.title}) not in sets
    winner = next(
        o for o in outcome.options if o.key == outcome.rankings.lowest_effective_cost.option_keys[0]
    )
    assert winner.offer_titles == (O1.title,)
    assert "STACKING_NOT_CONFIRMED" in {a.code for a in winner.assumptions}

    confirmed = O1.model_copy(update={"stackable_with": frozenset({O5.id})})
    both = only(purchase(150000), aurora(), offers=(confirmed, O5))
    assert (both.instant_discount, both.posted_offers) == (5000, 2000)
    assert both.effective_cost == D("141815.94")


def test_offer_that_cancels_rewards_can_lose():
    rewarding = card("cobalt", demo.COBALT)
    cancelling = offer("No rewards", "500", card_rewards_policy="NO_CARD_REWARDS")
    outcome = compare(purchase(30000), rewarding, offers=(cancelling,))  # 3% of 30,000 is 900
    options = {o.key: o for o in outcome.options}
    cheapest = options[outcome.rankings.lowest_effective_cost.option_keys[0]]
    lowest_price = options[outcome.rankings.lowest_payable.option_keys[0]]
    assert (cheapest.offer_ids, cheapest.expected.effective_cost) == ((), 29100)
    assert lowest_price.expected.payable == 29500 and lowest_price.expected.reward_value == 0


def test_no_cost_emi_still_costs_gst_and_a_fee():
    buy = purchase(150000, payment_mode="NO_COST_EMI", emi_months=6)
    result = only(buy, aurora(), offers=(O1,))
    amounts = {step.title: step.amount for step in result.steps if step.kind == "EMI_COST"}
    assert amounts == {"GST on interest": D("1142.95"), "EMI processing fee": D("234.82")}
    assert result.emi_extra == D("1377.77")
    assert result.effective_cost == D("151377.77")
    assert result.points == 0


def test_standard_emi_adds_interest():
    buy = purchase(120000, payment_mode="STANDARD_EMI", emi_months=12)
    result = only(buy, aurora())
    interest = next(s.amount for s in result.steps if s.title == "Interest")
    # 12 instalments of ₹10,830.997 on ₹1,20,000 at 15% a year
    assert interest is not None and abs(interest - D("9971.97")) < 1
    assert result.effective_cost > 129000


def test_card_without_emi_terms_is_not_guessed():
    outcome = compare(purchase(150000, payment_mode="NO_COST_EMI", emi_months=6), dune(), aurora())
    assert {o.card_slug: (o.status, o.reason) for o in outcome.options}["dune"] == (
        "INELIGIBLE",
        "NO_EMI_TERMS",
    )


def test_wallet_load_fee():
    result = only(purchase(10000, category="WALLET_LOAD", txn_type="WALLET_LOAD"), aurora())
    assert (result.payable, result.reward_value) == (D("10118.00"), 0)


def test_rule_change_between_two_dates():
    before = card("aurora", demo.aurora("4", "150"))
    assert only(purchase(15000), before).points == 400
    assert only(purchase(15000), aurora()).points == 375


def test_purchase_date_is_the_indian_calendar_date():
    assert ist_date(datetime(2026, 6, 30, 18, 40, tzinfo=UTC)) == date(2026, 7, 1)
    assert ist_date(datetime(2026, 6, 30, 18, 20, tzinfo=UTC)) == date(2026, 6, 30)


def test_worked_example_of_three_cards():
    cards = (aurora(), boreal(), cobalt())
    outcome = compare(purchase(150000), *cards, offers=(O1,))
    options = {o.key: o for o in outcome.options}
    aurora_with_offer = options[f"aurora|{O1.id}"]
    figures = {
        mode: (r.payable, r.points, r.points_value, r.effective_cost)
        for mode, r in aurora_with_offer.modes.items()
    }
    assert figures[Mode.EXPECTED] == (145000, 3625, D("1184.06"), D("143815.94"))
    assert figures[Mode.WORST] == (150000, 3750, D("1224.89"), D("148775.11"))
    assert options["boreal"].expected.effective_cost == D("148125.00")
    assert options["boreal"].modes[Mode.WORST].effective_cost == D("149625.00")
    assert options["cobalt"].expected.effective_cost == D("145500.00")
    assert options["cobalt"].modes[Mode.BEST].effective_cost == D("142500.00")

    def order(ranking) -> list[str]:
        return [key.split("|")[0] for key in ranking.option_keys]

    ranks = outcome.rankings
    assert order(ranks.lowest_payable) == ["aurora", "cobalt", "boreal"]
    assert order(ranks.highest_reward) == ["cobalt", "boreal", "aurora"]
    assert order(ranks.lowest_effective_cost) == ["aurora", "cobalt", "boreal"]
    assert {o.confidence for o in outcome.options} == {"MEDIUM"}

    asked = {q.key: q for q in outcome.questions}
    assert set(asked) == {"FACT:SHOPKART_PLUS_MEMBER", f"OFFER_USED:{O1.id}:aurora"}
    assert all(q.if_answer is True and q.winner_becomes == "cobalt" for q in asked.values())

    member = purchase(150000, answers={"FACT:SHOPKART_PLUS_MEMBER": True})
    again = compare(member, *cards, offers=(O1,))
    assert again.rankings.lowest_effective_cost.option_keys[0] == "cobalt"


def test_uncertain_category_code_gives_a_range():
    dinner = purchase(2000, merchant_slug=None, category="DINING", channel="OFFLINE", mccs=())
    outcome = compare(dinner, dune())
    option = outcome.options[0]
    rewards = {mode: r.reward_value for mode, r in option.modes.items()}
    assert rewards == {Mode.EXPECTED: 20, Mode.WORST: 20, Mode.BEST: 200}
    assert option.confidence == "LOW" and option.status == "UNCERTAIN"
    known = dinner.model_copy(update={"mccs": (MccEvidence(mcc="5812", confidence="CONFIRMED"),)})
    assert only(known, dune()).reward_value == 200
    possible = dinner.model_copy(update={"mccs": (MccEvidence(mcc="5812", confidence="POSSIBLE"),)})
    assert only(possible, dune()).reward_value == 20


def test_cashback_cap_overflows_to_the_base_rate():
    dinner = purchase(15000, category="DINING", mccs=(MccEvidence(mcc="5812", confidence="CONFIRMED"),))
    result = only(dinner, dune(usage={"dining_cycle": 0}))
    assert result.reward_value == D("1050.00")  # 1,000 on the first 10,000 and 1% of the remaining 5,000


def test_unrecorded_cap_usage_only_affects_the_worst_case():
    fresh = aurora()
    buy = purchase(3200, merchant_slug="stylestreet")
    assert {m: only(buy, fresh, mode=m).points for m in Mode} == {
        Mode.EXPECTED: 400, Mode.WORST: 80, Mode.BEST: 400,
    }  # fmt: skip
    recorded = fresh.model_copy(
        update={"cap_usage": {"partner_bonus_month": CapUsage(used=Decimal(4830), confirmed=False)}}
    )
    assert {m: only(buy, recorded, mode=m).points for m in Mode} == {
        Mode.EXPECTED: 250, Mode.WORST: 80, Mode.BEST: 250,
    }  # fmt: skip
    reached = buy.model_copy(update={"answers": {"CAP_REACHED:aurora:partner_bonus_month": True}})
    assert only(reached, fresh).points == 80


def test_card_without_rules_is_listed_not_hidden():
    unsupported = aurora().model_copy(update={"slug": "unknown", "rules": None})
    outcome = compare(purchase(1000), unsupported, boreal())
    assert {o.card_slug: o.status for o in outcome.options}["unknown"] == "UNSUPPORTED"
    assert outcome.rankings.lowest_payable.option_keys == ("boreal",)


def test_small_differences_are_called_practically_equal():
    outcome = compare(purchase(1000), aurora(), boreal())
    assert outcome.rankings.lowest_effective_cost.practically_equal
    big = compare(purchase(150000), aurora(), cobalt())
    assert not big.rankings.lowest_effective_cost.practically_equal


def test_old_verification_lowers_confidence():
    stale = compare(purchase(1000), cobalt(verified=date(2026, 6, 1)))
    assert stale.options[0].confidence == "LOW"


def test_users_own_offer_is_marked_as_unverified():
    mine = offer("Discount you entered", "750", origin="USER")
    outcome = compare(purchase(10000), cobalt(), offers=(mine,))
    option = next(o for o in outcome.options if o.offer_ids)
    assert option.expected.payable == 9250
    assert "USER_OFFER" in {a.code for a in option.assumptions}
