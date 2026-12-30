"""What we can tell from purchases the user recorded: how much of a limit is used, which offers are used."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.money import ZERO
from app.engines.purchase.models import CapUsage, Offer
from app.engines.rules.models import RuleSet
from app.models import RewardPrediction, Transaction, UserCard
from app.services.engine_inputs import period_bounds


def current_prediction(transaction: Transaction) -> RewardPrediction | None:
    """The latest expectation under the rules of the purchase date."""
    return next((p for p in reversed(transaction.predictions) if p.kind != "AT_RECOMMENDATION"), None)


def period_of(period: str, day: date, statement_day: int | None) -> tuple[date, date]:
    """An unknown statement cycle is treated as the calendar month."""
    bounds = period_bounds(period, day, statement_day) or period_bounds("CALENDAR_MONTH", day, None)
    assert bounds is not None  # noqa: S101
    return bounds


def cap_usage(
    db: Session, card: UserCard, rules: RuleSet, day: date, before: Transaction | None = None
) -> dict[str, CapUsage]:
    """Adds up what earlier recorded purchases of the same limit period used, in the order they were made."""
    usage = {}
    for cap in rules.content.caps:
        first, last = period_of(cap.period, day, card.statement_day)
        rows = db.scalars(
            select(Transaction)
            .where(Transaction.user_card_id == card.id, Transaction.transaction_date.between(first, last))
            .order_by(Transaction.transaction_date, Transaction.id)
            .options(selectinload(Transaction.predictions))
        )
        used = ZERO
        for row in rows:
            position = (row.transaction_date, row.id)
            if row.transaction_date > day or (before and position >= (before.transaction_date, before.id)):
                break
            used = max(used, Decimal(row.stated_usage.get(cap.cap_key, "0")))
            if prediction := current_prediction(row):
                for part in prediction.components:
                    if part["cap_key"] == cap.cap_key:
                        used += Decimal(part["cap_consumed"])
        usage[cap.cap_key] = CapUsage(used=min(used, cap.cap_amount), confirmed=False)
    return usage


def used_offers(db: Session, cards: Sequence[UserCard], offers: Sequence[Offer]) -> dict[str, bool]:
    """Offers the user says they already received on one of these cards."""
    if not cards or not offers:
        return {}
    ids = {offer.id for offer in offers}
    slugs = {card.card_product_id: card.card_product.slug for card in cards}
    rows = db.execute(
        select(Transaction.offer_ids, UserCard.card_product_id)
        .join(UserCard, UserCard.id == Transaction.user_card_id)
        .where(
            Transaction.user_id == cards[0].user_id,
            UserCard.card_product_id.in_(slugs),
            Transaction.offer_ids.overlap(list(ids)),
        )
    )
    return {
        f"OFFER_USED:{offer_id}:{slugs[product_id]}": True
        for used, product_id in rows
        for offer_id in used
        if offer_id in ids
    }
