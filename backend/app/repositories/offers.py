"""Loads published offers for the comparison engine."""

from collections.abc import Iterable, Sequence
from datetime import date
from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.engines.purchase.models import Offer
from app.engines.rules.models import Condition
from app.models import MerchantOffer, OfferCompatibility

_conditions: TypeAdapter[tuple[Condition, ...]] = TypeAdapter(tuple[Condition, ...])


def compatible_ids(db: Session, ids: Iterable[UUID]) -> dict[UUID, set[UUID]]:
    wanted = list(ids)
    pairs = db.execute(
        select(OfferCompatibility.first_offer_id, OfferCompatibility.second_offer_id).where(
            or_(OfferCompatibility.first_offer_id.in_(wanted), OfferCompatibility.second_offer_id.in_(wanted))
        )
    )
    result: dict[UUID, set[UUID]] = {}
    for first, second in pairs:
        result.setdefault(first, set()).add(second)
        result.setdefault(second, set()).add(first)
    return result


def to_engine(rows: Sequence[MerchantOffer], compatible: dict[UUID, set[UUID]]) -> list[Offer]:
    return [
        Offer.model_validate(
            {
                "id": row.id,
                "title": row.title,
                "offer_type": row.offer_type,
                "value_type": row.value_type,
                "value": row.value,
                "max_benefit": row.max_benefit,
                "conditions": _conditions.validate_python(row.conditions),
                "once_per_card": row.once_per_card,
                "card_rewards_policy": row.card_rewards_policy,
                "stackable_with": frozenset(compatible.get(row.id, ())),
                "citation_id": row.citation_id,
            }
        )
        for row in rows
    ]


def published_on(db: Session, merchant_id: UUID | None, day: date) -> list[Offer]:
    """Offers of this shop, and offers valid at every shop, on a purchase date."""
    rows = db.scalars(
        select(MerchantOffer)
        .where(
            MerchantOffer.status == "PUBLISHED",
            MerchantOffer.first_day <= day,
            MerchantOffer.last_day >= day,
            or_(MerchantOffer.merchant_id.is_(None), MerchantOffer.merchant_id == merchant_id),
        )
        .order_by(MerchantOffer.id)
    ).all()
    return to_engine(rows, compatible_ids(db, [row.id for row in rows]))
