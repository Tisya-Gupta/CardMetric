"""Compares the rewards a user received with what the published terms give, and looks for the reason.

Each possible reason is the same calculation with one assumption changed. A reason that needs a fact we
do not have becomes a question. Nothing here ever concludes that a bank made a mistake.
"""

from collections.abc import Callable, Mapping, Sequence
from datetime import date
from decimal import ROUND_CEILING, Decimal
from itertools import combinations

from app.core.money import ONE, ZERO, format_inr, format_quantity
from app.engines.purchase.models import MccEvidence, Mode
from app.engines.reconciliation import predict as p
from app.engines.reconciliation.models import (
    Bought,
    Component,
    Hypothesis,
    NextRules,
    Prediction,
    Question,
    Reconciliation,
    Reply,
)
from app.engines.rules import describe
from app.engines.rules import models as m

EMI = "EMI_CONVERTED"
REFUNDED = "REFUNDED"
EXCLUDED = "EXCLUDED_TYPE"
MERCHANT_CONDITIONS = (m.MerchantInSet, m.MccInSet, m.CategoryIn)


def cap_question_key(cap_key: str) -> str:
    return f"CAP_REACHED:{cap_key}"


def words(unit: str, value: Decimal) -> str:
    text = describe.quantity(unit, abs(value))
    return f"-{text}" if value < 0 else text


def _premise(reply: Reply | None, *, yes_means_true: bool = True):
    if reply is None or reply == "NOT_SURE":
        return "ASKABLE"
    return "CONFIRMED" if (reply == "YES") == yes_means_true else "REFUTED"


class Check:
    def __init__(
        self, prediction: Prediction, actual: Decimal, replies: Mapping[str, Reply],
        others: Sequence[NextRules],
    ) -> None:  # fmt: skip
        self.prediction, self.actual, self.replies, self.others = prediction, actual, replies, others
        self.bought = prediction.inputs
        rules = self.bought.card.rules
        assert rules is not None  # noqa: S101
        self.content = rules.content
        self.unit = prediction.unit
        self.tolerance = ONE * sum(1 for c in prediction.components if c.expected)
        self.known_mcc = any(e.confidence == "CONFIRMED" for e in self.bought.purchase.mccs)

    def near(self, value: Decimal, tolerance: Decimal | None = None) -> bool:
        return abs(value - self.actual) <= (self.tolerance if tolerance is None else tolerance)

    def _value(self, content: m.RuleContent | None = None, mode: Mode = Mode.EXPECTED, **changes) -> Decimal:
        bought = self.bought.model_copy(update=changes)
        if content is not None:
            rules = bought.card.rules
            assert rules is not None  # noqa: S101
            card = bought.card.model_copy(update={"rules": rules.model_copy(update={"content": content})})
            bought = bought.model_copy(update={"card": card})
        return p.total(p.lines(bought, mode), self.unit)

    def _changed_rules(self, change: Callable[[m.EarnRule], dict]) -> m.RuleContent:
        rules = tuple(rule.model_copy(update=change(rule)) for rule in self.content.earn_rules)
        return self.content.model_copy(update={"earn_rules": rules})

    def _found(self, code: str, title: str, value: Decimal | None, premise, explanation: str, **more):
        # A different calculation that gives the expected figure explains nothing.
        differs = value is not None and value != self.prediction.expected
        fits = value is not None and differs and self.near(value, max(self.tolerance, ONE))
        return Hypothesis(
            code=code, title=title, value=value, fits=fits, premise=premise, explanation=explanation, **more
        )

    # --- possible reasons ----------------------------------------------------------------------------

    def hypotheses(self) -> list[Hypothesis]:
        found: list[Hypothesis | None] = [
            *(self._cap_reached(c) for c in self.prediction.components),
            self._base_only(),
            self._better_rate(),
            *self._facts(),
            self._excluded(),
            self._emi(),
            self._rounding(),
            self._other_amount(),
            *self._refund_methods(),
            *(self._other_rules(o) for o in self.others),
        ]
        return [item for item in found if item]

    def _cap_reached(self, component: Component) -> Hypothesis | None:
        cap = next((c for c in self.content.caps if c.cap_key == component.cap_key), None)
        if cap is None or not component.expected:
            return None
        rule = next(r for r in self.content.earn_rules if r.rule_key == component.rule_key)
        title = "The limit on this reward was partly used"
        granted = component.expected - (self.prediction.expected - self.actual)
        if not ZERO < granted < component.expected:
            return Hypothesis(
                code="CAP_REACHED", title=title, value=None, fits=False, premise="UNKNOWABLE", explanation=""
            )
        if cap.cap_unit == "REWARD":
            blocks = ((cap.cap_amount - granted) / rule.rate).to_integral_value(rounding=ROUND_CEILING)
            spent = blocks * rule.rate_basis_amount
        else:
            spent = cap.cap_amount - granted * rule.rate_basis_amount / rule.rate
        usage = self.bought.card.cap_usage.get(cap.cap_key)
        key = cap_question_key(cap.cap_key)
        premise = _premise(self.replies.get(key))
        if usage and usage.confirmed:
            premise = "REFUTED"
        limit = describe.cap(cap, rule.reward_unit)
        what = describe.lower_first(rule.description)
        return self._found(
            "CAP_REACHED", title, self.actual, premise,
            f"This card limits “{what}” to {limit}. About {format_inr(spent)} of other spending under the same "
            "limit would explain exactly this difference.",
            key=key,
            question=f"Before this purchase, had you already spent about {format_inr(spent)} or more with this card "
            f"under the same limit ({what}, {limit})?",
        )  # fmt: skip

    def _base_only(self) -> Hypothesis | None:
        """The bank did not treat the shop as one that earns the better rate."""

        def depends(rule: m.EarnRule) -> bool:
            kinds = [c for c in rule.conditions if isinstance(c, MERCHANT_CONDITIONS)]
            return any(not (isinstance(c, m.MccInSet) and self.known_mcc) for c in kinds)

        dropped = [r for r in self.content.earn_rules if depends(r)]
        if not dropped:
            return None
        rules = tuple(r for r in self.content.earn_rules if r not in dropped)
        value = self._value(self.content.model_copy(update={"earn_rules": rules}))
        return self._found(
            "BASE_ONLY", "The better rate did not apply to this shop", value, "UNKNOWABLE",
            "This is what the card earns without its extra rate. The bank may have classified the shop "
            "differently, the payment may have gone through another company, or the limit was already used up.",
        )  # fmt: skip

    def _better_rate(self) -> Hypothesis | None:
        if not any(a.code == "MCC_UNCERTAIN" for a in self.prediction.result.assumptions):
            return None
        return self._found(
            "BETTER_RATE_APPLIED", "The shop qualified for the better rate", self._value(mode=Mode.BEST),
            "UNKNOWABLE",
            "We were not sure how the bank classifies this shop, so we left the better rate out. "
            "What you received matches the better rate.",
        )  # fmt: skip

    def _facts(self) -> list[Hypothesis]:
        found = []
        for item in self.prediction.result.assumptions:
            if item.code != "FACT_UNKNOWN" or not item.key or not item.question:
                continue
            purchase = self.bought.purchase
            for answer in (True, False):
                changed = purchase.model_copy(update={"answers": {**purchase.answers, item.key: answer}})
                value = self._value(purchase=changed)
                if value == self.prediction.expected:
                    continue
                found.append(
                    self._found(
                        "UNKNOWN_FACT", "Something about you that changes the rate", value, "ASKABLE",
                        "The rewards depend on something you have not told us yet.",
                        key=item.key, question=item.question,
                    )
                )  # fmt: skip
        return found

    def _excluded(self) -> Hypothesis | None:
        """The bank counted this as a kind of payment that earns nothing."""
        kinds = {t for e in self.content.exclusion_rules for c in e.conditions if isinstance(c, m.TxnTypeIn)
                 for t in c.types}  # fmt: skip
        by_code = any(
            isinstance(c, m.MccInSet | m.CategoryIn | m.MerchantInSet)
            for e in self.content.exclusion_rules
            for c in e.conditions
        )
        if not kinds and not (by_code and not self.known_mcc):
            return None
        title = "This kind of payment earns nothing"
        text = "The card's terms leave some kinds of payment out of its rewards."
        if by_code and not self.known_mcc:
            return self._found("EXCLUDED", title, ZERO, "UNKNOWABLE", text)
        names = sorted(kind.replace("_", " ").lower() for kind in kinds)
        listed = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} or {names[-1]}"
        return self._found(
            "EXCLUDED", title, ZERO, _premise(self.replies.get(EXCLUDED)), text, key=EXCLUDED,
            question=f"Was this a {listed} payment?",
        )  # fmt: skip

    def _emi(self) -> Hypothesis:
        value = min(self.actual, ZERO)
        return self._found(
            "EMI_CONVERSION", "The purchase was converted to EMI", value, _premise(self.replies.get(EMI)),
            "Banks usually cancel or take back rewards when a purchase is converted to EMI.",
            key=EMI, question="Did you convert this purchase to EMI after paying?",
        )  # fmt: skip

    def _rounding(self) -> Hypothesis:
        def change(rule: m.EarnRule) -> dict:
            blocks = rule.rounding_method == "FLOOR_BLOCKS"
            return {"rounding_method": "PRO_RATA_FLOOR" if blocks else "FLOOR_BLOCKS"}

        return self._found(
            "ALT_ROUNDING", "The bank rounds differently", self._value(self._changed_rules(change)),
            "UNKNOWABLE", "Rounding the amount in another way gives what you received.",
        )  # fmt: skip

    def _other_amount(self) -> Hypothesis | None:
        if not self.prediction.result.instant_discount:
            return None

        def change(rule: m.EarnRule) -> dict:
            charged = rule.reward_base == "CHARGED_AMOUNT"
            return {"reward_base": "PRE_DISCOUNT_AMOUNT" if charged else "CHARGED_AMOUNT"}

        return self._found(
            "REWARD_BASE_GROSS", "Rewards were counted on the other amount",
            self._value(self._changed_rules(change)), "UNKNOWABLE",
            "Counting rewards on the price before the discount, instead of after it or the other way round, "
            "gives what you received.",
        )  # fmt: skip

    def _refund_methods(self) -> list[Hypothesis]:
        if not self.bought.refunded:
            return []
        values: dict[str, Decimal] = {}
        for method in ("RECOMPUTE_NET", "PRO_RATA", "FULL_REVERSAL"):
            rules = [r.model_copy(update={"refund_method": method}) for r in self.content.earn_rules]
            values[method] = self._value(self.content.model_copy(update={"earn_rules": tuple(rules)}))
        values["NOT_REVERSED"] = self._value(refunded=ZERO)
        texts = {
            "RECOMPUTE_NET": "The bank seems to have worked the rewards out again on the amount left.",
            "PRO_RATA": "The bank seems to have taken back the same share of rewards as was refunded.",
            "FULL_REVERSAL": "The bank seems to have taken back all rewards of a partly refunded purchase.",
            "NOT_REVERSED": "The rewards for the refunded part have not been taken back yet.",
        }
        return [
            self._found(
                "REFUND_METHOD", "The refund was handled differently", value, "UNKNOWABLE", texts[name]
            )
            for name, value in values.items()
        ]

    def _other_rules(self, other: NextRules) -> Hypothesis:
        card = self.bought.card.model_copy(
            update={"rules": other.rules, "slug": other.card_slug, "network": other.network}
        )
        titles = {
            "RULE_VERSION_BOUNDARY": "Newer rules were applied",
            "WRONG_VARIANT": "You hold another version of this card",
        }
        return self._found(
            other.code, titles[other.code], self._value(card=card), _premise(self.replies.get(other.key)),
            other.explanation, key=other.key, question=other.question,
        )  # fmt: skip


CHECKED = {
    "CAP_REACHED": "limits on the reward",
    "BASE_ONLY": "whether the shop earned the better rate",
    "BETTER_RATE_APPLIED": "whether the shop earned the better rate",
    "UNKNOWN_FACT": "facts about you that change the rate",
    "EXCLUDED": "payments that earn nothing",
    "EMI_CONVERSION": "EMI conversion",
    "ALT_ROUNDING": "rounding",
    "REWARD_BASE_GROSS": "the amount rewards are counted on",
    "REFUND_METHOD": "how refunds are handled",
    "RULE_VERSION_BOUNDARY": "rule changes near this date",
    "WRONG_VARIANT": "other versions of this card",
}


def reconcile(
    prediction: Prediction, actuals: Sequence[Decimal], replies: Mapping[str, Reply], today: date,
    others: Sequence[NextRules] = (),
) -> Reconciliation:  # fmt: skip
    unit, expected = prediction.unit, prediction.expected
    if not actuals:
        overdue = today > prediction.post_by
        return Reconciliation(
            status="AWAITING_REWARDS", expected=expected,
            headline="No rewards recorded yet. Did they arrive?"
            if overdue
            else f"We expect {words(unit, expected)}.",
        )  # fmt: skip

    actual = sum(actuals, ZERO)
    check = Check(prediction, actual, replies, others)
    base = {
        "expected": expected, "actual": actual, "difference": actual - expected, "tolerance": check.tolerance,
    }  # fmt: skip
    received = f"You received {words(unit, actual)}; we expected {words(unit, expected)}."

    if check.near(expected):
        return Reconciliation(
            **base, status="MATCHED", confidence="CONFIRMED",
            headline="You received what the card's terms say you should.",
        )  # fmt: skip
    if waiting := _still_pending(prediction, check, today):
        names = " and ".join(describe.lower_first(c.title) for c in waiting)
        last = max(c.post_by for c in waiting)
        return Reconciliation(
            **base, status="AWAITING_REWARDS", causes=("BONUS_PENDING",), headline=received,
            explanations=(f"The rest ({names}) can still arrive until {_day(last)}.",),
        )  # fmt: skip

    tested = check.hypotheses()
    fits = _closest([h for h in tested if h.fits and h.premise != "REFUTED"], actual)
    checked = tuple(dict.fromkeys(CHECKED[h.code] for h in tested))
    result = {**base, "headline": received, "checked": checked, "hypotheses": tuple(tested)}

    confirmed = [h for h in fits if h.premise == "CONFIRMED"]
    askable = [h for h in fits if h.premise == "ASKABLE"]
    if confirmed:
        first = confirmed[0]
        return Reconciliation(
            **result, status="EXPLAINED_DIFFERENCE", causes=(first.code,), confidence="CONFIRMED",
            explanations=(first.explanation,),
        )  # fmt: skip
    if askable:
        questions = {h.key: Question(key=h.key, text=h.question) for h in askable if h.key and h.question}
        return Reconciliation(
            **result, status="INSUFFICIENT_INFORMATION", confidence="PROBABLE",
            causes=tuple(dict.fromkeys(f"{h.code}_POSSIBLE" for h in fits)),
            explanations=tuple(dict.fromkeys(h.explanation for h in fits)),
            questions=tuple(questions.values()),
        )  # fmt: skip
    if fits:
        return Reconciliation(
            **result, status="EXPLAINED_DIFFERENCE", confidence="PROBABLE",
            causes=tuple(dict.fromkeys(h.code for h in fits)),
            explanations=tuple(dict.fromkeys(h.explanation for h in fits)),
        )  # fmt: skip
    if actual > prediction.best + check.tolerance:
        return Reconciliation(
            **result, status="NEEDS_INVESTIGATION", causes=("UNMODELLED_PROMOTION",),
            explanations=(
                "You received more than the published terms explain. A promotion we do not track is the usual "
                "reason. There is nothing you need to do.",
            ),
        )  # fmt: skip
    return _unexplained(result, check, today)


def _closest(fits: list[Hypothesis], actual: Decimal) -> list[Hypothesis]:
    """A reason that gives exactly the figure received beats one that only comes near it."""
    exact = [h for h in fits if h.value == actual and h.code != "CAP_REACHED"]
    return [h for h in fits if h.value == actual] if exact else fits


def _day(day: date) -> str:
    return f"{day.day} {day:%B %Y}"


def _still_pending(prediction: Prediction, check: Check, today: date) -> list[Component]:
    """The rewards that are not here yet, when what did arrive is exactly the rest."""
    waiting = [c for c in prediction.components if c.expected and c.post_by >= today]
    for size in range(1, len(waiting) + 1):
        for group in combinations(waiting, size):
            if check.near(prediction.expected - sum((c.expected for c in group), ZERO)):
                return list(group)
    return []


def _unexplained(result: dict, check: Check, today: date) -> Reconciliation:
    questions, missing = [], []
    if check.replies.get(REFUNDED) == "YES":
        missing.append("Add the refund to this purchase, so that we can work out the rewards again.")
    elif check.replies.get(REFUNDED) != "NO":
        questions.append(Question(key=REFUNDED, text="Was any part of this purchase refunded?"))
    if check.replies.get(EMI) not in ("YES", "NO"):
        text = "Did you convert this purchase to EMI after paying?"
        questions.append(Question(key=EMI, text=text))
    if any(a.code == "MCC_UNCERTAIN" for a in check.prediction.result.assumptions):
        missing.append(
            "The rewards depend on the category code (MCC) of the shop. If your statement or bank app shows "
            "it, add it to this purchase."
        )
    if today <= check.prediction.post_by:
        missing.append(f"More rewards can still arrive until {_day(check.prediction.post_by)}.")
    if questions or missing:
        return Reconciliation(
            **result, status="INSUFFICIENT_INFORMATION", causes=("FACTS_MISSING",),
            questions=tuple(questions), missing=tuple(missing),
        )  # fmt: skip
    return Reconciliation(
        **result, status="NEEDS_INVESTIGATION", causes=("UNEXPLAINED_SHORTFALL",), ask_bank=True,
        explanations=(
            "Our reading of the published terms does not explain this difference. You may want to ask your bank.",
        ),
    )  # fmt: skip


def refunded(actual: Decimal | None, unit: str) -> Reconciliation:
    return Reconciliation(
        status="INVALIDATED_BY_REFUND", actual=actual,
        headline="This purchase was refunded, so rewards are not expected.",
        causes=("POINTS_MAY_BE_REVERSED",) if actual else (),
        explanations=(f"The {words(unit, actual)} you recorded may be taken back.",) if actual else (),
    )  # fmt: skip


def confirmed_mcc(mcc: str) -> tuple[MccEvidence, ...]:
    return (MccEvidence(mcc=mcc, confidence="CONFIRMED"),)


def bank_message(
    *, day: date, paid: Decimal, shop: str, card: str, unit: str, expected: Decimal, actual: Decimal
) -> str:
    """Text the user can send. It asks how the rewards were worked out and accuses nobody."""
    what = "reward points" if unit == "POINTS" else "cashback or store balance"
    figure = format_quantity if unit == "POINTS" else format_inr
    return (
        f"On {_day(day)} I paid {format_inr(paid)} at {shop} with my {card} credit card. From the card's published "
        f"terms I expected {figure(expected)} {what}, but {figure(actual)} were credited. "
        "Could you explain how the rewards for this purchase were calculated?"
    )


__all__ = ["Bought", "bank_message", "reconcile", "refunded"]
