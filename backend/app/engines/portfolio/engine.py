"""Replays a year of spending on a set of cards. Used to describe held cards and to test one more card.

Replaying uses the same calculation as a comparison, so limits, exclusions and point values are the same.
"""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any

from app.core.money import ZERO, q2
from app.engines.portfolio.models import (
    Advice,
    Assignment,
    CategoryChange,
    CategoryReturn,
    Context,
    Coverage,
    Fees,
    Simulation,
    Spend,
    Sufficiency,
    Used,
)
from app.engines.purchase.evaluate import evaluate
from app.engines.purchase.models import CapUsage, CardInput, Mode, ModeResult, Purchase
from app.engines.valuation.engine import Preference

MIN_NET_GAIN = Decimal(1500)
MIN_NET_SHARE = Decimal("0.005")
SAME_RETURN = Decimal("0.10")  # percentage points
WORTH_MENTIONING = Decimal(10)  # a smaller difference on one purchase is not called a missed opportunity
FEW_PURCHASES = 5
MANY_PURCHASES = 20
PERIOD_MONTHS = {"CALENDAR_MONTH": 1, "STATEMENT_CYCLE": 1, "CALENDAR_QUARTER": 3, "CALENDAR_YEAR": 12}


class Replay:
    """Keeps track of used limits while purchases are replayed in order."""

    def __init__(self, context: Context, preference: Preference, answers: Mapping[str, bool]) -> None:
        self.context, self.preference, self.answers = context, preference, answers
        self.used: dict[tuple[str, str, int], Decimal] = defaultdict(lambda: ZERO)
        self.known: dict[tuple, ModeResult] = {}

    def _bucket(self, period: str, month: int) -> int:
        return month // PERIOD_MONTHS[period]

    def result(self, spend: Spend, card: CardInput) -> ModeResult:
        assert card.rules is not None  # noqa: S101
        caps = card.rules.content.caps
        usage = {
            cap.cap_key: min(
                self.used[card.slug, cap.cap_key, self._bucket(cap.period, spend.month)], cap.cap_amount
            )
            for cap in caps
        }
        key = (card.rules.version_id, spend.model_copy(update={"month": 0}), tuple(usage.values()))
        if key not in self.known:
            purchase = Purchase(
                amount=spend.amount, purchase_date=spend.day or self.context.day, merchant_slug=spend.merchant_slug,
                category=spend.category, channel=spend.channel, txn_type=spend.txn_type, mccs=spend.mccs,
                payment_mode=spend.payment_mode, emi_months=spend.emi_months, answers=self.answers,
            )  # fmt: skip
            counted = {name: CapUsage(used=used, confirmed=True) for name, used in usage.items()}
            card = card.model_copy(update={"cap_usage": counted})
            self.known[key] = evaluate(purchase, card, (), self.preference, self.context.gst, Mode.EXPECTED)
        return self.known[key]

    def spend(self, spend: Spend, card: CardInput, result: ModeResult) -> None:
        assert card.rules is not None  # noqa: S101
        periods = {cap.cap_key: cap.period for cap in card.rules.content.caps}
        for line in result.earn_lines:
            if line.cap_key:
                bucket = self._bucket(periods[line.cap_key], spend.month)
                self.used[card.slug, line.cap_key, bucket] += line.cap_consumed

    def net_value(self, result: ModeResult) -> Decimal:
        """Rewards minus what the card adds to the cost: a fee on wallet loads, or interest on an EMI."""
        return result.reward_value - result.fees_at_payment - result.emi_extra


def replay_best(
    spends: Sequence[Spend], cards: Sequence[CardInput], context: Context, preference: Preference,
    answers: Mapping[str, bool],
) -> list[Assignment]:  # fmt: skip
    """For each purchase in order, the card that returns most at that moment."""
    replay = Replay(context, preference, answers)
    chosen = []
    for spend in spends:
        results = [(replay.result(spend, card), card) for card in cards]
        if not results:
            chosen.append(Assignment(card_slug=None, value=ZERO))
            continue
        # The first card wins a tie, so a card that is already held is never replaced for nothing.
        best, card = max(results, key=lambda pair: replay.net_value(pair[0]))
        replay.spend(spend, card, best)
        chosen.append(Assignment(card_slug=card.slug, value=replay.net_value(best)))
    return chosen


def compare_used(
    items: Sequence[tuple[Spend, str, Sequence[CardInput]]], context: Context, preference: Preference,
    answers: Mapping[str, bool],
) -> list[Used | None]:  # fmt: skip
    """Follows the cards really used. Each item has the cards under the rules of its own purchase date.

    None when the card used has no verified rules for that date, because nothing can be compared then.
    """
    replay = Replay(context, preference, answers)
    found: list[Used | None] = []
    for spend, used_slug, cards in items:
        results = {card.slug: (replay.result(spend, card), card) for card in cards}
        if used_slug not in results:
            found.append(None)
            continue
        result, card = results.pop(used_slug)
        value = replay.net_value(result)
        others = {slug: replay.net_value(other) for slug, (other, _) in results.items()}
        best = max(others, key=lambda slug: others[slug], default=None)
        replay.spend(spend, card, result)
        if best is not None and others[best] - value >= WORTH_MENTIONING:
            found.append(Used(value=value, better_card=best, better_value=others[best]))
        else:
            found.append(Used(value=value, better_card=None, better_value=value))
    return found


def sufficiency(recorded: int, has_declared: bool) -> Sufficiency:
    """How far conclusions can be trusted. NONE means that no conclusion is shown at all."""
    if has_declared:
        return "HIGH" if recorded >= MANY_PURCHASES else "MEDIUM"
    if recorded < FEW_PURCHASES:
        return "NONE"
    return "MEDIUM" if recorded >= MANY_PURCHASES else "LOW"


def _percent(value: Decimal, amount: Decimal) -> Decimal:
    return q2(value * 100 / amount) if amount else ZERO


def coverage(
    spends: Sequence[Spend], cards: Sequence[CardInput], context: Context, preference: Preference,
    answers: Mapping[str, bool],
) -> list[Coverage]:  # fmt: skip
    """What each held card returns per category when it is used for all of that category."""
    groups: dict[str, list[Spend]] = defaultdict(list)
    for spend in spends:
        groups[spend.category].append(spend)
    found = []
    for category, items in groups.items():
        amount = sum((s.amount for s in items), ZERO)
        returns = []
        for card in cards:
            value = sum((a.value for a in replay_best(items, [card], context, preference, answers)), ZERO)
            returns.append(CategoryReturn(card_slug=card.slug, value=value, percent=_percent(value, amount)))
        returns.sort(key=lambda r: -r.value)
        found.append(Coverage(category=category, amount=amount, returns=tuple(returns)))
    return sorted(found, key=lambda c: (-c.amount, c.category))


def overlaps(found: Sequence[Coverage]) -> dict[tuple[str, str], list[str]]:
    """Pairs of cards that return nearly the same, with the categories. Cards that return nothing do not count."""
    pairs: dict[tuple[str, str], list[str]] = defaultdict(list)
    for item in found:
        useful = [r for r in item.returns if r.value > 0]
        for index, first in enumerate(useful):
            for second in useful[index + 1 :]:
                if first.percent - second.percent <= SAME_RETURN:
                    a, b = sorted((first.card_slug, second.card_slug))
                    pairs[a, b].append(item.category)
    return dict(sorted(pairs.items(), key=lambda pair: (-len(pair[1]), pair[0])))


def yearly_fees(card: CardInput, spent: Decimal, gst: Decimal) -> Fees:
    assert card.rules is not None  # noqa: S101
    annual, joining, waived = ZERO, ZERO, False
    for fee in card.rules.content.fees:
        if fee.fee_type not in ("ANNUAL", "JOINING"):
            continue
        amount = q2(fee.amount * (1 + (gst if fee.gst_applicable else ZERO)))
        if fee.fee_type == "JOINING":
            joining += amount
        elif amount and fee.waiver_annual_spend is not None and spent >= fee.waiver_annual_spend:
            waived = True
        else:
            annual += amount
    return Fees(annual=annual, joining=joining, is_waived=waived)


def simulate(
    spends: Sequence[Spend], held: Sequence[CardInput], candidate: CardInput, before: Sequence[Assignment],
    context: Context, preference: Preference, answers: Mapping[str, bool],
) -> Simulation:  # fmt: skip
    after = replay_best(spends, [*held, candidate], context, preference, answers)
    earned = given_up = moved = ZERO
    rows: dict[str, dict[str, Any]] = {}
    for spend, old, new in zip(spends, before, after, strict=True):
        row = rows.setdefault(
            spend.category,
            {
                "amount": ZERO,
                "moved": ZERO,
                "before": ZERO,
                "after": ZERO,
                "cards": defaultdict(lambda: ZERO),
            },
        )
        row["amount"] += spend.amount
        row["before"] += old.value
        row["after"] += new.value
        row["cards"][old.card_slug] += spend.amount
        if new.card_slug == candidate.slug:
            earned, given_up, moved = earned + new.value, given_up + old.value, moved + spend.amount
            row["moved"] += spend.amount
    gain = sum((a.value for a in after), ZERO) - sum((b.value for b in before), ZERO)
    fees = yearly_fees(candidate, moved, context.gst)
    changes = [
        CategoryChange(
            category=category, amount=row["amount"], moved=row["moved"], before=row["before"], after=row["after"],
            before_card=max(row["cards"], key=row["cards"].__getitem__),
        )
        for category, row in rows.items()
    ]  # fmt: skip
    return Simulation(
        card_slug=candidate.slug, earned=earned, given_up=given_up, gain=gain, moved=moved, fees=fees,
        net=gain - fees.total,
        categories=tuple(sorted(changes, key=lambda c: (c.before - c.after, -c.amount, c.category))),
    )  # fmt: skip


def advise(
    spends: Sequence[Spend], held: Sequence[CardInput], candidates: Sequence[CardInput], context: Context,
    preference: Preference, answers: Mapping[str, bool],
) -> Advice:  # fmt: skip
    """At most one card, and only when it clearly pays for itself. There is no commercial input."""
    before = replay_best(spends, held, context, preference, answers)
    tested = [simulate(spends, held, c, before, context, preference, answers) for c in candidates]
    tested.sort(key=lambda s: (-s.net, s.card_slug))
    yearly = sum((s.amount for s in spends), ZERO)
    threshold = max(MIN_NET_GAIN, q2(yearly * MIN_NET_SHARE))
    best = tested[0] if tested else None
    return Advice(
        outcome="RECOMMENDED" if best and best.net >= threshold else "NO_CHANGE", yearly_spend=yearly,
        current_value=sum((a.value for a in before), ZERO), threshold=threshold, best=best, tested=tuple(tested),
    )  # fmt: skip
