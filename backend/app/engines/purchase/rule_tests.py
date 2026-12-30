"""Runs the hand-calculated examples of a rule version against its rules."""

from datetime import date

from app.core.money import ZERO, format_inr, format_quantity
from app.engines.purchase.evaluate import evaluate
from app.engines.purchase.models import CapUsage, CardInput, MccEvidence, Mode, Purchase
from app.engines.rules.models import RuleContent, RuleSet, TestCase
from app.engines.valuation.engine import Preference


def run_case(case: TestCase, card: CardInput, day: date) -> tuple[str, str] | None:
    """None when the result is as expected, otherwise (expected, calculated) in words."""
    purchase = Purchase(
        amount=case.amount, purchase_date=day, merchant_slug=case.merchant_slug, category=case.category,
        channel=case.channel, txn_type=case.txn_type, payment_mode=case.payment_mode,
        mccs=(MccEvidence(mcc=case.mcc, confidence="CONFIRMED"),) if case.mcc else (),
        answers={f"FACT:{fact}": value for fact, value in case.facts.items()},
    )  # fmt: skip
    result = evaluate(purchase, card, (), Preference(), ZERO, Mode.EXPECTED)
    cashback = result.cashback + result.merchant_balance
    if (result.points, cashback) == (case.expected_points, case.expected_cashback):
        return None

    def words(points, money) -> str:
        return f"{format_quantity(points)} points and {format_inr(money)}"

    return words(case.expected_points, case.expected_cashback), words(result.points, cashback)


def failing_cases(content: RuleContent, rules: RuleSet, card: CardInput, day: date) -> list[dict[str, str]]:
    unused = {cap.cap_key: CapUsage(used=ZERO, confirmed=True) for cap in content.caps}
    card = card.model_copy(update={"rules": rules, "cap_usage": unused})
    problems = []
    for case in content.test_cases:
        if outcome := run_case(case, card, day):
            expected, calculated = outcome
            message = f"Expected {expected}, but the rules give {calculated}"
            problems.append({"where": case.case_key, "message": message})
    return problems
