"""What a purchase should earn, including after a partial refund."""

from collections.abc import Sequence
from datetime import timedelta
from decimal import Decimal

from app.core.money import ZERO, floor_whole, q2_down
from app.engines.purchase.evaluate import evaluate
from app.engines.purchase.models import EarnLine, Mode, ModeResult
from app.engines.reconciliation.models import Bought, Component, Prediction
from app.engines.rules.models import EarnRule, RuleContent
from app.engines.valuation.engine import value_points


def card_unit(content: RuleContent) -> str:
    """The unit a card pays in. Cards with several units are checked in the one of their first rule."""
    return content.earn_rules[0].reward_unit if content.earn_rules else "POINTS"


def run(bought: Bought, mode: Mode, *, refunded: Decimal = ZERO) -> ModeResult:
    purchase = bought.purchase
    if refunded:
        purchase = purchase.model_copy(update={"amount": purchase.amount - refunded})
    return evaluate(purchase, bought.card, bought.offers, bought.preference, bought.gst, mode)


def _round_down(value: Decimal, unit: str) -> Decimal:
    return floor_whole(value) if unit == "POINTS" else q2_down(value)


def _kept(rule: EarnRule, before: EarnLine | None, after: EarnLine | None, share: Decimal) -> EarnLine | None:
    """What stays of one rule's reward once part of the amount was refunded."""
    if rule.refund_method == "RECOMPUTE_NET" or before is None:
        return after
    if rule.refund_method == "FULL_REVERSAL":
        return before.model_copy(update={"granted": ZERO, "cap_consumed": ZERO})
    taken = _round_down(before.granted * share, before.unit)
    used = before.cap_consumed - _round_down(before.cap_consumed * share, before.unit)
    return before.model_copy(update={"granted": before.granted - taken, "cap_consumed": used})


def lines(bought: Bought, mode: Mode) -> dict[str, EarnLine]:
    """Earned rewards per rule, after refunds."""
    before = {line.rule_key: line for line in run(bought, mode).earn_lines}
    if not bought.refunded:
        return before
    charged = run(bought, mode).charged
    if bought.refunded >= charged:
        return {}
    after = {line.rule_key: line for line in run(bought, mode, refunded=bought.refunded).earn_lines}
    assert bought.card.rules is not None  # noqa: S101
    found = {}
    for rule in bought.card.rules.content.earn_rules:
        key = rule.rule_key
        if line := _kept(rule, before.get(key), after.get(key), bought.refunded / charged):
            found[key] = line
    return found


def total(found: dict[str, EarnLine], unit: str) -> Decimal:
    return sum((line.granted for line in found.values() if line.unit == unit), ZERO)


def predict(bought: Bought) -> Prediction:
    assert bought.card.rules is not None  # noqa: S101
    content = bought.card.rules.content
    unit = card_unit(content)
    by_mode = {mode: lines(bought, mode) for mode in Mode}
    components = _components(content.earn_rules, by_mode, bought, unit)
    totals = [total(by_mode[mode], unit) for mode in Mode]
    day = bought.purchase.purchase_date
    partial = bought.refunded if bought.refunded < run(bought, Mode.EXPECTED).charged else ZERO
    default = max((rule.posting_lag_days for rule in content.earn_rules), default=0)
    return Prediction.model_validate(
        {
            "unit": unit,
            "expected": total(by_mode[Mode.EXPECTED], unit),
            "worst": min(totals),
            "best": max(totals),
            "components": components,
            "value": _worth(bought, content, total(by_mode[Mode.EXPECTED], unit), unit),
            "post_by": max((c.post_by for c in components), default=day + timedelta(days=default)),
            "inputs": bought,
            "modes": {mode: run(bought, mode, refunded=partial) for mode in Mode},
        }
    )


def _worth(bought: Bought, content: RuleContent, expected: Decimal, unit: str) -> Decimal:
    if unit != "POINTS" or not expected:
        return expected
    return value_points(expected, content.redemption_options, bought.preference, bought.gst).value


def _components(
    rules: Sequence[EarnRule], by_mode: dict[Mode, dict[str, EarnLine]], bought: Bought, unit: str
) -> tuple[Component, ...]:
    found = []
    for rule in rules:
        if rule.reward_unit != unit:
            continue
        amounts = {
            mode: by_mode[mode][rule.rule_key].granted if rule.rule_key in by_mode[mode] else ZERO
            for mode in Mode
        }
        line = by_mode[Mode.EXPECTED].get(rule.rule_key)
        if not any(amounts.values()) and line is None:
            continue
        found.append(
            Component(
                rule_key=rule.rule_key, title=rule.description, expected=amounts[Mode.EXPECTED],
                worst=min(amounts.values()), best=max(amounts.values()),
                post_by=bought.purchase.purchase_date + timedelta(days=rule.posting_lag_days),
                cap_key=rule.cap_key, cap_consumed=line.cap_consumed if line else ZERO,
            )
        )  # fmt: skip
    return tuple(found)
