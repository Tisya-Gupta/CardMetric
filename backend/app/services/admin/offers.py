"""The life of an offer: draft, review by a second person, publish, withdraw."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import NotFound, ValidationFailed
from app.core.hashing import jsonable
from app.core.timeutil import utc_now
from app.engines.rules.models import MccInSet, MerchantInSet
from app.models import AdminUser, Merchant, MerchantOffer, OfferCompatibility, SourceCitation
from app.schemas.admin import OfferRequest
from app.services import audit
from app.services.admin.rule_versions import IllegalState, MakerChecker


def list_offers(db: Session) -> Sequence[MerchantOffer]:
    return db.scalars(
        select(MerchantOffer).order_by(MerchantOffer.last_day.desc(), MerchantOffer.id.desc())
    ).all()


def get(db: Session, offer_id: UUID, *, lock: bool = False) -> MerchantOffer:
    query = select(MerchantOffer).where(MerchantOffer.id == offer_id)
    offer = db.scalar(query.with_for_update(of=MerchantOffer) if lock else query)
    if offer is None:
        raise NotFound("Offer not found")
    return offer


def _require(offer: MerchantOffer, *states: str) -> None:
    if offer.status not in states:
        raise IllegalState(f"This offer is {offer.status.replace('_', ' ').lower()}")


def _log(db: Session, admin: AdminUser, action: str, offer: MerchantOffer, **details: str) -> None:
    audit.record(
        db, action=f"OFFER.{action}", entity_type="merchant_offer", entity_id=offer.id,
        actor_type="ADMIN", actor_id=admin.id, details={"title": offer.title, **details},
    )  # fmt: skip


def _apply(db: Session, offer: MerchantOffer, data: OfferRequest) -> None:
    merchant = db.scalar(select(Merchant).where(Merchant.slug == data.merchant_slug))
    if data.merchant_slug and merchant is None:
        raise ValidationFailed(errors=[{"field": "merchant_slug", "message": "Unknown shop"}])
    if data.citation_id and db.get(SourceCitation, data.citation_id) is None:
        raise ValidationFailed(errors=[{"field": "citation_id", "message": "Unknown citation"}])
    if any(isinstance(c, MerchantInSet | MccInSet) for c in data.conditions):
        raise ValidationFailed(
            errors=[{"field": "conditions", "message": "Offers cannot use merchant or MCC lists"}]
        )
    offer.merchant_id = merchant.id if merchant else None
    offer.conditions = jsonable(data.conditions)
    for name, value in data.model_dump(exclude={"merchant_slug", "conditions"}).items():
        setattr(offer, name, value)


def create(db: Session, admin: AdminUser, data: OfferRequest, *, is_demo: bool = False) -> MerchantOffer:
    offer = MerchantOffer(created_by=admin.id, is_demo=is_demo)
    _apply(db, offer, data)
    db.add(offer)
    db.flush()
    _log(db, admin, "CREATE", offer)
    db.commit()
    db.refresh(offer)
    return offer


def update(db: Session, admin: AdminUser, offer_id: UUID, data: OfferRequest) -> MerchantOffer:
    offer = get(db, offer_id, lock=True)
    _require(offer, "DRAFT")
    _apply(db, offer, data)
    offer.created_by = admin.id
    _log(db, admin, "EDIT", offer)
    db.commit()
    db.refresh(offer)
    return offer


def submit(db: Session, admin: AdminUser, offer_id: UUID) -> MerchantOffer:
    offer = get(db, offer_id, lock=True)
    _require(offer, "DRAFT")
    if offer.citation is None:
        raise ValidationFailed(errors=[{"field": "citation_id", "message": "Attach a source citation"}])
    if not offer.citation.quote_verified and not offer.citation.reviewer_note:
        raise ValidationFailed(
            errors=[{"field": "citation_id", "message": "The quote was not found in its document"}]
        )
    offer.status, offer.rejection_reason = "IN_REVIEW", None
    _log(db, admin, "SUBMIT", offer)
    db.commit()
    return offer


def publish(db: Session, admin: AdminUser, offer_id: UUID) -> MerchantOffer:
    offer = get(db, offer_id, lock=True)
    _require(offer, "IN_REVIEW")
    if offer.created_by == admin.id:
        raise MakerChecker()
    offer.status, offer.reviewed_by, offer.published_at = "PUBLISHED", admin.id, utc_now()
    _log(db, admin, "PUBLISH", offer)
    db.commit()
    return offer


def reject(db: Session, admin: AdminUser, offer_id: UUID, reason: str) -> MerchantOffer:
    offer = get(db, offer_id, lock=True)
    _require(offer, "IN_REVIEW")
    offer.status, offer.rejection_reason = "DRAFT", reason
    _log(db, admin, "REJECT", offer, reason=reason)
    db.commit()
    return offer


def withdraw(db: Session, admin: AdminUser, offer_id: UUID, reason: str) -> MerchantOffer:
    """Stops an offer from being used in new comparisons. Old comparisons keep their stored result."""
    offer = get(db, offer_id, lock=True)
    _require(offer, "PUBLISHED")
    offer.status, offer.withdrawn_at = "WITHDRAWN", utc_now()
    _log(db, admin, "WITHDRAW", offer, reason=reason)
    db.commit()
    return offer


def delete_draft(db: Session, admin: AdminUser, offer_id: UUID) -> None:
    offer = get(db, offer_id, lock=True)
    _require(offer, "DRAFT")
    _log(db, admin, "DELETE_DRAFT", offer)
    db.delete(offer)
    db.commit()


def set_compatible(db: Session, admin: AdminUser, offer_id: UUID, other_id: UUID, *, combine: bool) -> None:
    offer, other = get(db, offer_id), get(db, other_id)
    if offer.id == other.id:
        raise ValidationFailed("Choose a different offer")
    if offer.merchant_id and other.merchant_id and offer.merchant_id != other.merchant_id:
        raise ValidationFailed("These offers belong to different shops")
    first, second = sorted((offer.id, other.id))
    if combine:
        values = {"first_offer_id": first, "second_offer_id": second, "confirmed_by": admin.id}
        db.execute(insert(OfferCompatibility).values(values).on_conflict_do_nothing())
    else:
        db.execute(
            delete(OfferCompatibility).where(
                OfferCompatibility.first_offer_id == first, OfferCompatibility.second_offer_id == second
            )
        )
    _log(db, admin, "ALLOW_COMBINING" if combine else "STOP_COMBINING", offer, other=other.title)
    db.commit()
