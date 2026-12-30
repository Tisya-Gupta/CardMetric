"""Compares every held card for one purchase and ranks them in three separate ways."""

from collections.abc import Callable, Iterable, Sequence
from datetime import date
from decimal import Decimal
from itertools import combinations
from typing import Any

from app.engines.purchase.conditions import all_of, check
from app.engines.purchase.evaluate import EMI_MODES, evaluate
from app.engines.purchase.models import (
    Assumption,
    CardInput,
    Confidence,
    Mode,
    ModeResult,
    Offer,
    Option,
    Outcome,
    Purchase,
    Question,
    Ranking,
    Rankings,
    RejectedOffer,
    Tri,
)
from app.engines.rules import describe
from app.engines.valuation.engine import Preference

MAX_OFFERS = 8
MAX_QUESTIONS = 6
FRESH_DAYS = 90
MATERIAL_FLOOR = Decimal(100)
MATERIAL_SHARE = Decimal("0.001")
UNCERTAIN_VALUES = {"PROFILE_FALLBACK", "TRANSFER_ESTIMATE", "UPPER_BOUND_VALUE", "CONFLICTING_SOURCE_VALUES"}
CONFIDENCE_ORDER: dict[Confidence, int] = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}


def _offer_rejections(
    purchase: Purchase, card: CardInput, offers: Iterable[Offer]
) -> tuple[list[Offer], list[RejectedOffer]]:
    """Drop offers that certainly do not apply, keeping the reason."""
    usable, rejected = [], []
    for offer in offers:
        results = [(c, check(c, purchase, card, Mode.BEST, purchase.amount)) for c in offer.conditions]
        if all_of(r for _, r in results) is Tri.FALSE:
            failed = next(c for c, r in results if r is Tri.FALSE)
            rejected.append(
                RejectedOffer(title=offer.title, reason=f"Only valid {describe.condition(failed)}")
            )
        else:
            usable.append(offer)
    return usable[:MAX_OFFERS], rejected


def _stackable(first: Offer, second: Offer) -> bool:
    return second.id in first.stackable_with or first.id in second.stackable_with


def offer_sets(offers: Sequence[Offer]) -> list[tuple[Offer, ...]]:
    """Largest combinations in which every pair is confirmed to combine, plus using no offer at all."""
    ordered = sorted(offers, key=lambda o: str(o.id))
    valid = [
        chosen
        for size in range(1, len(ordered) + 1)
        for chosen in combinations(ordered, size)
        if all(_stackable(a, b) for a, b in combinations(chosen, 2))
    ]
    ids = [frozenset(o.id for o in chosen) for chosen in valid]
    return [
        (),
        *(chosen for chosen, key in zip(valid, ids, strict=True) if not any(key < other for other in ids)),
    ]


def _confidence(card: CardInput, modes: dict[Mode, ModeResult], amount: Decimal, today: date) -> Confidence:
    assert card.rules is not None  # noqa: S101
    expected = modes[Mode.EXPECTED]
    valuation = expected.valuation
    if (today - card.rules.last_verified_on).days > FRESH_DAYS:
        return "LOW"
    if valuation and "NO_REDEMPTION_OPTION" in valuation.warnings:
        return "LOW"
    spread = modes[Mode.WORST].effective_cost - modes[Mode.BEST].effective_cost
    unanswerable = any(a.code == "MCC_UNCERTAIN" for mode in modes.values() for a in mode.assumptions)
    if unanswerable and spread > (amount - expected.effective_cost) / 10:
        return "LOW"
    risky_terms = any(t.impact != "MAY_INCREASE" for t in card.rules.content.unmodelled_terms)
    asserted = any(a.code == "USER_OFFER" for a in expected.assumptions)
    uncertain_value = bool(valuation and set(valuation.warnings) & UNCERTAIN_VALUES)
    if spread or risky_terms or asserted or uncertain_value:
        return "MEDIUM"
    return "HIGH"


def _notes(card: CardInput, result: ModeResult, today: date) -> tuple[str, ...]:
    assert card.rules is not None  # noqa: S101
    notes = []
    if result.merchant_balance:
        notes.append("Paid as store balance, which can be used only at that shop")
    for code in result.valuation.warnings if result.valuation else ():
        if text := VALUATION_NOTES.get(code):
            notes.append(text)
    if card.rules.content.points_expiry_months and result.points:
        notes.append(f"Points expire after {card.rules.content.points_expiry_months} months")
    notes.extend(f"Not included: {term.description}" for term in card.rules.content.unmodelled_terms)
    if (age := (today - card.rules.last_verified_on).days) > FRESH_DAYS:
        notes.append(f"These terms were last checked {age} days ago")
    return tuple(notes)


VALUATION_NOTES = {
    "UPPER_BOUND_VALUE": "The bank says “up to” for this point value, so you may get less",
    "CONFLICTING_SOURCE_VALUES": "The bank's own documents give different values; the lower one is used",
    "TRANSFER_ESTIMATE": "The value of a partner mile is our estimate, not a bank figure",
    "BELOW_MIN_REDEMPTION": "These points alone are below the minimum you can redeem",
    "MONTHLY_LIMIT": "Part of the points is valued lower because of a monthly redemption limit",
    "PROFILE_FALLBACK": "Your preferred way of redeeming is not available on this card, so another one is used",
    "CUSTOM_VALUE_CLAMPED": "Your value per point is above anything the bank documents, so it was lowered",
    "NO_REDEMPTION_OPTION": "No verified way to redeem these points, so they are valued at ₹0",
}


def _merge_assumptions(modes: Iterable[ModeResult]) -> tuple[Assumption, ...]:
    merged: dict[str, Assumption] = {}
    for mode in modes:
        for item in mode.assumptions:
            merged.setdefault(item.key or item.text, item)
    return tuple(merged[key] for key in sorted(merged))


def _dominates(first: Option, second: Option) -> bool:
    better = False
    for mode in Mode:
        a, b = first.modes[mode], second.modes[mode]
        pairs = [
            (-a.payable, -b.payable), (a.reward_value, b.reward_value), (-a.effective_cost, -b.effective_cost)
        ]  # fmt: skip
        if any(x < y for x, y in pairs):
            return False
        better = better or any(x > y for x, y in pairs)
    return better


def card_options(
    purchase: Purchase, card: CardInput, offers: Sequence[Offer], preference: Preference, gst: Decimal,
    today: date,
) -> list[Option]:  # fmt: skip
    if card.rules is None:
        return [Option(key=card.slug, card_slug=card.slug, status="UNSUPPORTED", reason="NO_VERIFIED_RULES")]
    has_emi_terms = any(f.fee_type == "EMI_INTEREST_APR" for f in card.rules.content.fees)
    if purchase.payment_mode in EMI_MODES and not has_emi_terms:
        return [Option(key=card.slug, card_slug=card.slug, status="INELIGIBLE", reason="NO_EMI_TERMS")]

    usable, rejected = _offer_rejections(purchase, card, sorted(offers, key=lambda o: str(o.id)))
    sets = offer_sets(usable)
    unconfirmed = Assumption(
        code="STACKING_NOT_CONFIRMED",
        text="Offers are not combined unless the bank confirms that they can be",
    )
    options = []
    for chosen in sets:
        modes = {mode: evaluate(purchase, card, chosen, preference, gst, mode) for mode in Mode}
        spread = len({(r.payable, r.reward_value) for r in modes.values()}) > 1
        assumptions = _merge_assumptions(modes.values())
        if chosen and len(chosen) < len(usable):
            assumptions = (*assumptions, unconfirmed)
        options.append(
            Option(
                key="|".join([card.slug, *(str(o.id) for o in chosen)]),
                card_slug=card.slug,
                status="UNCERTAIN" if spread else "ELIGIBLE",
                offer_ids=tuple(o.id for o in chosen),
                offer_titles=tuple(o.title for o in chosen),
                confidence=_confidence(card, modes, purchase.amount, today),
                modes=modes,
                assumptions=assumptions,
                notes=_notes(card, modes[Mode.EXPECTED], today),
                rejected_offers=tuple(rejected),
            )
        )
    kept: list[Option] = []
    for index, option in enumerate(options):
        others = [o for position, o in enumerate(options) if position != index]
        same_as_earlier = any(_equal(option, earlier) for earlier in options[:index])
        if not same_as_earlier and not any(_dominates(other, option) for other in others):
            kept.append(option)
    return kept


def _equal(first: Option, second: Option) -> bool:
    return all(
        (first.modes[m].payable, first.modes[m].reward_value)
        == (second.modes[m].payable, second.modes[m].reward_value)
        for m in Mode
    )


def _rank(
    options: Sequence[Option], key: Callable[[Option], tuple[Any, ...]], measure: Callable[[Option], Decimal],
    price: Decimal,
) -> Ranking:  # fmt: skip
    best: dict[str, Option] = {}
    for option in sorted(options, key=key):
        best.setdefault(option.card_slug, option)
    order = sorted(best.values(), key=key)
    material = max(MATERIAL_FLOOR, price * MATERIAL_SHARE)
    close = len(order) > 1 and abs(measure(order[0]) - measure(order[1])) < material
    return Ranking(option_keys=tuple(o.key for o in order), practically_equal=close)


def rank_all(options: Sequence[Option], price: Decimal) -> Rankings:
    """Each card appears once per ranking, with its best option for that ranking."""
    ranked = [o for o in options if o.status in ("ELIGIBLE", "UNCERTAIN")]

    def tail(option: Option) -> tuple[Any, ...]:
        worst = option.modes[Mode.WORST]
        return CONFIDENCE_ORDER[option.confidence], worst.effective_cost

    return Rankings(
        lowest_payable=_rank(
            ranked, lambda o: (o.expected.payable, *tail(o), o.key), lambda o: o.expected.payable, price
        ),
        highest_reward=_rank(
            ranked,
            lambda o: (
                -o.expected.reward_value,
                CONFIDENCE_ORDER[o.confidence],
                -o.modes[Mode.WORST].reward_value,
                o.key,
            ),
            lambda o: o.expected.reward_value,
            price,
        ),
        lowest_effective_cost=_rank(
            ranked,
            lambda o: (o.expected.effective_cost, *tail(o), o.expected.payable, o.key),
            lambda o: o.expected.effective_cost,
            price,
        ),
    )


def _winner(rankings: Rankings) -> str | None:
    keys = rankings.lowest_effective_cost.option_keys
    return keys[0].split("|")[0] if keys else None


def optimise(
    purchase: Purchase, cards: Sequence[CardInput], offers: Sequence[Offer], preference: Preference,
    gst: Decimal, today: date,
) -> Outcome:  # fmt: skip
    ordered = sorted(cards, key=lambda c: c.slug)

    def calculate(variant: Purchase) -> list[Option]:
        return [o for card in ordered for o in card_options(variant, card, offers, preference, gst, today)]

    options = calculate(purchase)
    rankings = rank_all(options, purchase.amount)
    winner = _winner(rankings)

    unknowns: dict[str, tuple[Assumption, str]] = {}
    for option in options:
        for item in option.assumptions:
            if item.key:
                unknowns.setdefault(item.key, (item, option.card_slug))
    questions = []
    if len(rankings.lowest_effective_cost.option_keys) > 1:
        for key in sorted(unknowns)[:MAX_QUESTIONS]:
            item, slug = unknowns[key]
            for answer in (True, False):
                variant = purchase.model_copy(update={"answers": {**purchase.answers, key: answer}})
                changed = _winner(rank_all(calculate(variant), purchase.amount))
                if changed and changed != winner:
                    questions.append(
                        Question(
                            key=key,
                            text=item.question or item.text,
                            card_slug=slug,
                            if_answer=answer,
                            winner_becomes=changed,
                        )
                    )
                    break
    return Outcome(options=tuple(options), rankings=rankings, questions=tuple(questions))
