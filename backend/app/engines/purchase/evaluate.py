"""Works out what one purchase costs and earns on one card, under one treatment of unknown facts.

Pure functions over decimals: no clock, no database, no randomness. Every figure comes with its step.
"""

from collections.abc import Sequence
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

from app.core.money import ONE, ZERO, floor_whole, format_inr, format_quantity, plain, q2
from app.engines.purchase.conditions import all_of, check, helps, hurts
from app.engines.purchase.emi import emi_cost
from app.engines.purchase.models import (
    Assumption,
    CapUsage,
    CardInput,
    ConditionCheck,
    EarnLine,
    Mode,
    ModeResult,
    Offer,
    Purchase,
    Step,
    Tri,
)
from app.engines.rules import describe
from app.engines.rules import models as m
from app.engines.valuation.engine import Preference, Valuation, value_points

EMI_MODES = ("NO_COST_EMI", "STANDARD_EMI")


def apply_rate(base: Decimal, rule: m.EarnRule) -> Decimal:
    exact = base * rule.rate / rule.rate_basis_amount
    match rule.rounding_method:
        case "FLOOR_BLOCKS":
            return floor_whole(base / rule.rate_basis_amount) * rule.rate
        case "PRO_RATA_FLOOR":
            return floor_whole(exact)
        case "PRO_RATA_HALF_UP":
            return exact.quantize(ONE, rounding=ROUND_HALF_UP)
        case "PRO_RATA_2DP_DOWN":
            return exact.quantize(Decimal("0.01"), rounding=ROUND_DOWN)


def offer_used_key(offer: Offer, card: CardInput) -> str:
    return f"OFFER_USED:{offer.id}:{card.slug}"


def cap_key(card: CardInput, key: str) -> str:
    return f"CAP_REACHED:{card.slug}:{key}"


def offer_benefit(offer: Offer, basis: Decimal) -> Decimal:
    benefit = offer.value if offer.value_type == "FLAT" else q2(basis * offer.value / 100)
    if offer.max_benefit is not None:
        benefit = min(benefit, offer.max_benefit)
    return min(benefit, basis)


class Evaluation:
    """Collects steps, condition checks and assumptions while one option is worked out."""

    def __init__(
        self, purchase: Purchase, card: CardInput, offers: Sequence[Offer], preference: Preference,
        gst: Decimal, mode: Mode,
    ) -> None:  # fmt: skip
        assert card.rules is not None  # noqa: S101
        self.purchase, self.card, self.mode, self.gst = purchase, card, mode, gst
        self.content = card.rules.content
        self.offers = sorted(offers, key=lambda o: str(o.id))
        self.preference = preference
        self.steps: list[Step] = []
        self.checks: list[ConditionCheck] = []
        self.assumptions: dict[str, Assumption] = {}

    # --- helpers -------------------------------------------------------------------------------------

    def _assume(self, item: Assumption) -> None:
        self.assumptions.setdefault(item.key or f"{item.code}:{item.text}", item)

    def _conditions(self, subject: str, conditions: Sequence[m.Condition], charged: Decimal) -> Tri:
        results = []
        for item in conditions:
            result = check(item, self.purchase, self.card, self.mode, charged)
            results.append(result)
            text = describe.condition(item, self.content)
            self.checks.append(ConditionCheck(subject=subject, text=text, result=result))
        overall = all_of(results)
        if overall is Tri.UNKNOWN:
            for item, result in zip(conditions, results, strict=True):
                if result is Tri.UNKNOWN:
                    self._assume(self._unknown(subject, item))
        return overall

    def _unknown(self, subject: str, item: m.Condition) -> Assumption:
        if isinstance(item, m.UserFactEquals):
            return Assumption(
                code="FACT_UNKNOWN", key=f"FACT:{item.fact}", question=item.question,
                text=f"{subject}: we don't know this about you, so it is left out",
            )  # fmt: skip
        return Assumption(
            code="MCC_UNCERTAIN",
            text=f"{subject}: depends on how the shop's bank classifies the payment, which nobody can see "
            "before paying",
        )

    # --- stages --------------------------------------------------------------------------------------

    def run(self) -> ModeResult:
        purchase = self.purchase
        self.steps.append(Step(kind="PRICE", title="Price", amount=purchase.amount))
        applied, charged = self._offers()
        instant = purchase.amount - charged
        fees = self._payment_fees(charged)
        payable = charged + fees
        self.steps.append(Step(kind="PAYABLE", title="You pay", amount=payable))
        emi_extra = self._emi(charged)

        lines = self._earn(applied, charged)
        by_unit = {
            unit: sum((x.granted for x in lines if x.unit == unit), ZERO) for unit in describe.UNIT_LABEL
        }
        posted = self._posted(applied, charged)
        valuation = self._value(by_unit["POINTS"])
        points_value = valuation.value if valuation else ZERO
        reward = q2(by_unit["CASHBACK_INR"] + by_unit["MERCHANT_BALANCE_INR"] + posted + points_value)
        effective = payable + emi_extra - reward
        self.steps.append(
            Step(
                kind="EFFECTIVE",
                title="Effective cost",
                amount=effective,
                detail=" ".join(
                    [
                        f"{format_inr(payable)} paid",
                        *([f"+ {format_inr(emi_extra)} EMI cost"] if emi_extra else []),
                        f"− {format_inr(reward)} rewards",
                    ]
                ),
            )
        )
        return ModeResult(
            payable=payable, instant_discount=instant, fees_at_payment=fees, emi_extra=emi_extra,
            charged=charged, points=by_unit["POINTS"], cashback=by_unit["CASHBACK_INR"],
            merchant_balance=by_unit["MERCHANT_BALANCE_INR"], posted_offers=posted,
            points_value=points_value, reward_value=reward, effective_cost=effective, valuation=valuation,
            earn_lines=tuple(lines), steps=tuple(self.steps), checks=tuple(self.checks),
            assumptions=tuple(self.assumptions[key] for key in sorted(self.assumptions)),
        )  # fmt: skip

    def _offers(self) -> tuple[list[Offer], Decimal]:
        applied, charged = [], self.purchase.amount
        for offer in self.offers:
            usable = helps(self._conditions(offer.title, offer.conditions, charged), self.mode)
            if offer.origin == "USER":
                self._assume(
                    Assumption(
                        code="USER_OFFER",
                        text=f"{offer.title}: you told us about this, we have not verified it",
                    )
                )
            if usable and offer.once_per_card and not self._unused(offer):
                usable = False
                self.steps.append(Step(kind="SKIPPED", title=offer.title, detail="Counted as already used"))
            if not usable:
                continue
            applied.append(offer)
            if offer.offer_type == "INSTANT_DISCOUNT":
                benefit = offer_benefit(offer, charged)
                charged -= benefit
                self.steps.append(
                    Step(
                        kind="DISCOUNT",
                        title=offer.title,
                        amount=-benefit,
                        citation_id=offer.citation_id,
                        detail="Taken off at checkout",
                    )
                )
        return applied, charged

    def _unused(self, offer: Offer) -> bool:
        key = offer_used_key(offer, self.card)
        used = self.purchase.answers.get(key)
        if used is not None:
            return not used
        self._assume(
            Assumption(
                code="OFFER_ASSUMED_UNUSED",
                key=key,
                text=f"You have not used the offer “{offer.title}” on this card before",
                question=f"Have you already used the offer “{offer.title}” on {self.card.name}?",
            )
        )
        return self.mode is not Mode.WORST

    def _with_gst(self, amount: Decimal, taxed: bool) -> Decimal:
        return amount + (q2(amount * self.gst) if taxed else ZERO)

    def _payment_fees(self, charged: Decimal) -> Decimal:
        total = ZERO
        for fee in self.content.fees:
            if fee.fee_type not in ("TXN_PERCENT", "TXN_FLAT"):
                continue
            title = describe.fee(fee)
            if not hurts(self._conditions(title, fee.conditions, charged), self.mode):
                continue
            net = q2(charged * fee.amount / 100) if fee.fee_type == "TXN_PERCENT" else fee.amount
            amount = self._with_gst(net, fee.gst_applicable)
            total += amount
            self.steps.append(
                Step(
                    kind="FEE",
                    title="Card fee",
                    amount=amount,
                    rule_key=fee.fee_key,
                    citation_id=fee.citation_id,
                    detail=title[0].upper() + title[1:],
                )
            )
        return total

    def _emi(self, charged: Decimal) -> Decimal:
        purchase = self.purchase
        if purchase.payment_mode not in EMI_MODES or not purchase.emi_months:
            return ZERO
        no_cost = purchase.payment_mode == "NO_COST_EMI"
        extra = ZERO
        for fee in self.content.fees:
            if fee.fee_type == "EMI_INTEREST_APR":
                cost = emi_cost(charged, purchase.emi_months, fee.amount, self.gst, no_cost=no_cost)
                tax = cost.gst_on_interest if fee.gst_applicable else ZERO
                extra += tax
                if not no_cost:
                    extra += cost.interest
                    self.steps.append(
                        Step(
                            kind="EMI_COST",
                            title="Interest",
                            amount=cost.interest,
                            citation_id=fee.citation_id,
                            detail=f"{plain(fee.amount)}% a year over {purchase.emi_months} months",
                        )
                    )
                self.steps.append(
                    Step(
                        kind="EMI_COST",
                        title="GST on interest",
                        amount=tax,
                        citation_id=fee.citation_id,
                        detail=f"{purchase.emi_months} payments of {format_inr(cost.monthly)}; the bank charges GST on "
                        f"{format_inr(cost.interest)} interest"
                        + (" even when the shop covers it" if no_cost else ""),
                    )
                )
            elif fee.fee_type == "EMI_PROCESSING":
                amount = self._with_gst(fee.amount, fee.gst_applicable)
                extra += amount
                self.steps.append(
                    Step(
                        kind="EMI_COST",
                        title="EMI processing fee",
                        amount=amount,
                        citation_id=fee.citation_id,
                        detail=describe.fee(fee),
                    )
                )
        return extra

    def _earn(self, applied: Sequence[Offer], charged: Decimal) -> list[EarnLine]:
        blocked = next((o for o in applied if o.card_rewards_policy == "NO_CARD_REWARDS"), None)
        excluded: dict[str, m.ExclusionRule] = {}
        for exclusion in self.content.exclusion_rules:
            if hurts(self._conditions(exclusion.description, exclusion.conditions, charged), self.mode):
                self.steps.append(
                    Step(
                        kind="EXCLUSION",
                        title=exclusion.description,
                        rule_key=exclusion.rule_key,
                        citation_id=exclusion.citation_id,
                    )
                )
                for key in exclusion.excludes_rule_keys or [r.rule_key for r in self.content.earn_rules]:
                    excluded.setdefault(key, exclusion)

        candidates: list[m.EarnRule] = []
        for rule in sorted(self.content.earn_rules, key=lambda r: (-r.priority, r.rule_key)):
            if blocked:
                self._skip(rule, f"The offer “{blocked.title}” cancels card rewards")
            elif rule.rule_key in excluded:
                self._skip(rule, excluded[rule.rule_key].description)
            elif helps(self._conditions(rule.description, rule.conditions, charged), self.mode):
                candidates.append(rule)
            else:
                self._skip(rule, "Its conditions are not met")

        gross = any(o.card_rewards_policy == "REWARDS_ON_GROSS" for o in applied)
        headroom = {cap.cap_key: self._headroom(cap, candidates) for cap in self.content.caps}
        lines: list[EarnLine] = []
        winners: set[str] = set()
        remaining: dict[str, Decimal] = {}  # part of the amount a capped rule could not reward, per group
        for rule in candidates:
            base = self.purchase.amount if gross or rule.reward_base == "PRE_DISCOUNT_AMOUNT" else charged
            group = rule.exclusive_group
            if group and group in winners:
                if not remaining.get(group):
                    self._skip(rule, "A better rate of this card applies")
                    continue
                base = min(base, remaining[group])
            elif rule.min_txn_amount is not None and base < rule.min_txn_amount:
                self._skip(rule, f"Below the minimum of {format_inr(rule.min_txn_amount)}")
                continue
            line = self._line(rule, base, headroom)
            lines.append(line)
            if group:
                winners.add(group)
                uncovered = self._uncovered(rule, base, line)
                remaining[group] = uncovered if rule.rate_semantics == "TOTAL" else ZERO
        return lines

    def _skip(self, rule: m.EarnRule, reason: str) -> None:
        self.steps.append(
            Step(
                kind="SKIPPED",
                title=rule.description,
                detail=reason,
                rule_key=rule.rule_key,
                citation_id=rule.citation_id,
            )
        )

    def _headroom(self, cap: m.RewardCap, rules: Sequence[m.EarnRule]) -> Decimal:
        users = [r for r in rules if r.cap_key == cap.cap_key]
        if not users:
            return cap.cap_amount
        key = cap_key(self.card, cap.cap_key)
        usage = self.card.cap_usage.get(cap.cap_key, CapUsage(used=ZERO, confirmed=False))
        answer = self.purchase.answers.get(key)
        if answer is True:
            return ZERO
        if answer is None and not usage.confirmed:
            limit = describe.cap(cap, users[0].reward_unit)
            known = (
                describe.quantity(users[0].reward_unit, usage.used)
                if cap.cap_unit == "REWARD"
                else format_inr(usage.used)
            )
            self._assume(
                Assumption(
                    code="CAP_USAGE_ASSUMED",
                    key=key,
                    text=f"{users[0].description}: limited to {limit}. We count {known} as already used, from the "
                    "purchases you recorded",
                    question=f"{self.card.name}: have you already reached the limit of {limit} "
                    f"({describe.lower_first(users[0].description)})?",
                )
            )
            if self.mode is Mode.WORST:
                return ZERO
        return max(cap.cap_amount - usage.used, ZERO)

    def _line(self, rule: m.EarnRule, base: Decimal, headroom: dict[str, Decimal]) -> EarnLine:
        cap = next((c for c in self.content.caps if c.cap_key == rule.cap_key), None)
        eligible = min(base, headroom[cap.cap_key]) if cap and cap.cap_unit == "SPEND_INR" else base
        raw = apply_rate(base, rule)
        granted = apply_rate(eligible, rule)
        if rule.per_txn_cap is not None:
            raw, granted = min(raw, rule.per_txn_cap), min(granted, rule.per_txn_cap)
        consumed = ZERO
        if cap and cap.cap_unit == "REWARD":
            granted = min(granted, headroom[cap.cap_key])
            consumed = granted
        elif cap:
            consumed = eligible
        if cap:
            headroom[cap.cap_key] -= consumed

        detail = f"{describe.rate(rule)} on {format_inr(base)}"
        detail = detail[0].upper() + detail[1:]
        if rule.rounding_method == "FLOOR_BLOCKS" and base % rule.rate_basis_amount:
            blocks = floor_whole(base / rule.rate_basis_amount)
            detail += (
                f", counting {format_quantity(blocks)} full blocks of {format_inr(rule.rate_basis_amount)}"
            )
        if granted < raw:
            detail += f". {describe.quantity(rule.reward_unit, raw)} before the limit"
            if cap:
                detail += f" of {describe.cap(cap, rule.reward_unit)}"
        self.steps.append(
            Step(
                kind="EARN",
                title=rule.description,
                detail=detail,
                amount=granted,
                rule_key=rule.rule_key,
                unit="POINTS" if rule.reward_unit == "POINTS" else "INR",
                citation_id=rule.citation_id,
            )
        )
        return EarnLine(
            rule_key=rule.rule_key, unit=rule.reward_unit, base=base, raw=raw, granted=granted,
            cap_key=rule.cap_key, cap_consumed=consumed,
        )  # fmt: skip

    @staticmethod
    def _uncovered(rule: m.EarnRule, base: Decimal, line: EarnLine) -> Decimal:
        """How much of the amount earned nothing because this rule reached its cap."""
        if line.granted >= line.raw or not rule.rate:
            return ZERO
        needed = line.granted / rule.rate
        if rule.rounding_method == "FLOOR_BLOCKS":
            needed = needed.to_integral_value(rounding="ROUND_CEILING")
        return max(base - needed * rule.rate_basis_amount, ZERO)

    def _posted(self, applied: Sequence[Offer], charged: Decimal) -> Decimal:
        total = ZERO
        for offer in applied:
            if offer.offer_type == "POSTED_CASHBACK":
                benefit = offer_benefit(offer, charged)
                total += benefit
                self.steps.append(
                    Step(
                        kind="POSTED",
                        title=offer.title,
                        amount=benefit,
                        citation_id=offer.citation_id,
                        detail="Credited later",
                    )
                )
        return total

    def _value(self, points: Decimal) -> Valuation | None:
        if not points:
            return None
        valuation = value_points(points, self.content.redemption_options, self.preference, self.gst)
        if valuation.option_key is None:
            detail = "This card has no usable redemption option in its verified terms"
        else:
            detail = (
                f"{format_quantity(points)} points as {valuation.label}: ₹{plain(valuation.per_point)} each"
            )
            if any(r.fee_per_point and r.option.option_key == valuation.option_key for r in valuation.rated):
                detail += " after the redemption fee"
        citation = next(
            (r.option.citation_id for r in valuation.rated if r.option.option_key == valuation.option_key),
            None,
        )
        self.steps.append(
            Step(
                kind="VALUATION",
                title="Value of the points",
                detail=detail,
                amount=valuation.value,
                citation_id=citation,
            )
        )
        return valuation


def evaluate(
    purchase: Purchase, card: CardInput, offers: Sequence[Offer], preference: Preference, gst: Decimal,
    mode: Mode,
) -> ModeResult:  # fmt: skip
    """gst is a fraction, for example 0.18."""
    return Evaluation(purchase, card, offers, preference, gst, mode).run()
