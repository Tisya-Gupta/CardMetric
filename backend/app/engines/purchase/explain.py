"""Turns a stored calculation into plain sentences. It adds no numbers of its own."""

from collections.abc import Sequence

from app.core.money import format_inr, format_quantity
from app.engines.purchase.models import Mode, Option
from app.engines.rules.describe import lower_first

REASONS = {
    "NO_VERIFIED_RULES": "Nobody has verified this card's reward terms for that date yet, so it can't be compared.",
    "NO_EMI_TERMS": "The verified terms of this card do not include EMI charges, so an EMI can't be calculated.",
}


def summary(option: Option, card_name: str) -> list[str]:
    if not option.modes:
        return [REASONS.get(option.reason or "", "This card can't be compared.")]
    result = option.expected
    lines = []

    paid = f"With {card_name} you pay {format_inr(result.payable)}"
    if result.instant_discount:
        paid += f" after {format_inr(result.instant_discount)} off"
    if result.fees_at_payment:
        paid += f", including {format_inr(result.fees_at_payment)} in card fees"
    lines.append(paid + ".")

    earned = []
    if result.points:
        text = f"{format_quantity(result.points)} points"
        if result.valuation and result.valuation.label:
            text += (
                f", worth about {format_inr(result.points_value)} as {lower_first(result.valuation.label)}"
            )
        earned.append(text)
    if result.cashback:
        earned.append(f"{format_inr(result.cashback)} cashback")
    if result.merchant_balance:
        earned.append(f"{format_inr(result.merchant_balance)} as store balance")
    if result.posted_offers:
        earned.append(f"{format_inr(result.posted_offers)} from an offer, credited later")
    if earned:
        lines.append(f"You earn {_join(earned)}.")
    else:
        cause = next((s.title for s in result.steps if s.kind == "EXCLUSION"), None)
        cause = cause or next((s.detail for s in result.steps if s.kind == "SKIPPED"), None)
        lines.append(
            "This purchase earns no rewards on this card" + (f": {lower_first(cause)}." if cause else ".")
        )
    if result.emi_extra:
        lines.append(f"EMI adds {format_inr(result.emi_extra)} in charges.")
    lines.append(f"That makes the effective cost {format_inr(result.effective_cost)}.")

    worst, best = option.modes[Mode.WORST].effective_cost, option.modes[Mode.BEST].effective_cost
    if worst != best:
        lines.append(
            f"Depending on the assumptions below, it can be anywhere from {format_inr(best)} to {format_inr(worst)}."
        )
    return lines


def _join(items: Sequence[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"
