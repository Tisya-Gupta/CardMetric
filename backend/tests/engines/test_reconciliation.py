"""The golden cases R1 to R11 of the testing plan."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.cli import demo_data as demo
from app.engines.purchase.models import CapUsage, MccEvidence, Purchase
from app.engines.reconciliation.models import Bought, NextRules
from app.engines.reconciliation.predict import predict
from app.engines.reconciliation.reconcile import reconcile, refunded
from tests.engines.data import GST, aurora, boreal, card, cobalt, content, dune, offer

D = Decimal
DAY = date(2026, 12, 10)
LATE = DAY + timedelta(days=60)
SURE = {"EMI_CONVERTED": "NO", "REFUNDED": "NO"}
CAP = "CAP_REACHED:partner_bonus_month"


def bought(amount, item=None, *, shop="stylestreet", category="FASHION", usage=None, **extra) -> Bought:
    item = item or aurora()
    caps = {c.cap_key: CapUsage(used=D(0), confirmed=False) for c in item.rules.content.caps} | (usage or {})
    values = {
        "amount": D(amount), "purchase_date": DAY, "merchant_slug": shop, "category": category,
        "channel": "ONLINE", "mccs": (MccEvidence(mcc="5651", confidence="LIKELY"),),
    } | extra.pop("purchase", {})  # fmt: skip
    item = item.model_copy(update={"cap_usage": caps})
    return Bought(purchase=Purchase(**values), card=item, gst=GST, **extra)


def check(item: Bought, *actual, today=LATE, replies=None, others=()):
    return reconcile(
        predict(item), [D(a) for a in actual], SURE if replies is None else replies, today, others
    )


def test_prediction_by_component():
    prediction = predict(bought(3200))
    assert [(c.rule_key, c.expected, c.worst, c.best) for c in prediction.components] == [
        ("base_earn", 80, 80, 80), ("partner_bonus", 320, 0, 320),
    ]  # fmt: skip
    assert (prediction.expected, prediction.worst, prediction.best) == (400, 80, 400)
    assert prediction.post_by == DAY + timedelta(days=45)


@pytest.mark.parametrize("actual", ["400", "399", "402"])  # R1, R2
def test_matches_within_one_unit_per_rule(actual):
    result = check(bought(3200), actual)
    assert (result.status, result.tolerance) == ("MATCHED", 2)


def test_partly_used_limit_becomes_a_question():  # R3
    result = check(bought(3200), "250")
    assert (result.status, result.causes) == ("INSUFFICIENT_INFORMATION", ("CAP_REACHED_POSSIBLE",))
    assert [q.key for q in result.questions] == [CAP]
    assert "₹48,400" in result.questions[0].text


def test_answers_settle_the_limit_question():  # R3a, R3b
    yes = check(bought(3200), "250", replies=SURE | {CAP: "YES"})
    assert (yes.status, yes.causes, yes.confidence) == ("EXPLAINED_DIFFERENCE", ("CAP_REACHED",), "CONFIRMED")
    no = check(bought(3200), "250", replies=SURE | {CAP: "NO"})
    assert (no.status, no.causes, no.ask_bank) == ("NEEDS_INVESTIGATION", ("UNEXPLAINED_SHORTFALL",), True)
    unsure = check(bought(3200), "250", replies=SURE | {CAP: "NOT_SURE"})
    assert unsure.status == "INSUFFICIENT_INFORMATION" and unsure.questions


def test_known_usage_rules_the_limit_out():
    known = {"partner_bonus_month": CapUsage(used=D(0), confirmed=True)}
    assert check(bought(3200, usage=known), "250").status == "NEEDS_INVESTIGATION"


def test_bonus_can_arrive_later():  # R4, R4a
    early = check(bought(3200), "80", today=DAY + timedelta(days=20))
    assert (early.status, early.causes) == ("AWAITING_REWARDS", ("BONUS_PENDING",))
    late = check(bought(3200), "80")
    assert (late.status, late.causes, late.confidence) == ("EXPLAINED_DIFFERENCE", ("BASE_ONLY",), "PROBABLE")


def test_full_refund():  # R5
    assert refunded(None, "POINTS").status == "INVALIDATED_BY_REFUND"
    assert refunded(D(400), "POINTS").causes == ("POINTS_MAY_BE_REVERSED",)


def test_partial_refund_and_its_method():  # R6
    item = bought(15000, shop="freshbasket", category="GROCERIES", refunded=D(4500))
    assert predict(item).expected == 260
    result = check(item, "263")
    assert (result.status, result.causes) == ("EXPLAINED_DIFFERENCE", ("REFUND_METHOD",))
    assert "same share" in result.explanations[0]


def test_nothing_recorded():  # R7
    assert check(bought(3200)).status == "AWAITING_REWARDS"
    assert check(bought(3200)).headline != check(bought(3200), today=DAY).headline


def test_more_than_expected_is_information():  # R8
    result = check(bought(3200), "600")
    assert (result.status, result.causes, result.ask_bank) == (
        "NEEDS_INVESTIGATION", ("UNMODELLED_PROMOTION",), False,
    )  # fmt: skip


def test_clawback_asks_about_emi():  # R11
    item = bought(5000, cobalt(), shop="shopkart")
    result = check(item, "150", "-300", replies={})
    assert result.status == "INSUFFICIENT_INFORMATION"
    assert "EMI_CONVERTED" in [q.key for q in result.questions]
    settled = check(item, "150", "-300", replies={"EMI_CONVERTED": "YES"})
    assert (settled.status, settled.causes) == ("EXPLAINED_DIFFERENCE", ("EMI_CONVERSION",))


def test_missing_facts_are_asked_before_suggesting_the_bank():
    result = check(bought(3200), "37", replies={})
    assert (result.status, len(result.questions)) == ("INSUFFICIENT_INFORMATION", 2)
    assert check(bought(3200), "37").ask_bank is True
    early = check(bought(3200), "37", today=DAY + timedelta(days=2))
    assert early.status == "INSUFFICIENT_INFORMATION" and "still arrive" in early.missing[0]


def test_unknown_membership_is_asked():
    result = check(bought(9999, cobalt(), shop="shopkart"), "499")
    assert result.causes == ("UNKNOWN_FACT_POSSIBLE",)
    assert [q.key for q in result.questions] == ["FACT:SHOPKART_PLUS_MEMBER"]


def test_unknown_shop_code():
    unsure = {"mccs": (MccEvidence(mcc="5814", confidence="POSSIBLE"),)}
    item = bought(2000, dune(), shop="quickbite", category="FOOD_DELIVERY", purchase=unsure)
    assert predict(item).expected == 20
    assert check(item, "200").causes == ("BETTER_RATE_APPLIED",)
    assert "MCC" in check(item, "7").missing[0]
    known = {"mccs": (MccEvidence(mcc="5814", confidence="CONFIRMED"),)}
    assert predict(bought(2000, dune(), shop="quickbite", purchase=known)).expected == 200


def test_rewards_on_the_price_before_discount():
    item = bought(5000, offers=(offer("Sale", "1000"),), shop="freshbasket")
    assert (predict(item).expected, predict(item).result.charged) == (100, 4000)
    assert check(item, "125").causes == ("REWARD_BASE_GROSS",)


def test_rules_that_changed_nearby():
    later = NextRules(
        code="RULE_VERSION_BOUNDARY", key="POSTED_ON_OR_AFTER:2026-12-12", question="Posted later?",
        explanation="New rules", rules=boreal().rules, card_slug="aurora", network="VISA",
    )  # fmt: skip
    item = bought(3000, shop="freshbasket", category="GROCERIES")
    result = check(item, "300", others=(later,))
    assert result.causes == ("RULE_VERSION_BOUNDARY_POSSIBLE",)
    yes = check(item, "300", others=(later,), replies=SURE | {later.key: "YES"})
    assert (yes.status, yes.confidence) == ("EXPLAINED_DIFFERENCE", "CONFIRMED")


def test_excluded_payment_is_expected_to_earn_nothing():
    fuel = bought(2000, purchase={"txn_type": "FUEL"})
    assert predict(fuel).expected == 0 and check(fuel, "0").status == "MATCHED"
    zero = check(bought(3200), "0")
    assert "EXCLUDED_POSSIBLE" in zero.causes and [q.key for q in zero.questions] == ["EXCLUDED_TYPE"]


@pytest.mark.parametrize(
    ("method", "kept"), [("PRO_RATA", 263), ("FULL_REVERSAL", 0), ("RECOMPUTE_NET", 260)]
)
def test_refund_methods(method, kept):
    terms = content(demo.aurora("5", "200"))
    rules = tuple(r.model_copy(update={"refund_method": method}) for r in terms.earn_rules)
    item = card("aurora", terms.model_copy(update={"earn_rules": rules}))
    assert predict(bought(15000, item, shop="freshbasket", refunded=D(4500))).expected == kept


@given(amount=st.integers(1, 200_000), build=st.sampled_from([aurora, boreal, cobalt, dune]),
       refund=st.integers(0, 100))  # fmt: skip
def test_receiving_what_was_expected_always_matches(amount, build, refund):  # P10
    item = bought(amount, build(), refunded=D(amount * refund // 101))
    prediction = predict(item)
    assert prediction.worst <= prediction.expected <= prediction.best
    result = reconcile(prediction, [prediction.expected], {}, LATE)
    assert result.status == "MATCHED"
