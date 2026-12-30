from uuid import UUID

from fastapi import APIRouter, Response
from pydantic import TypeAdapter
from sqlalchemy.orm import Session

from app.api.dependencies.auth import CurrentAdmin, Db, Editor, Reviewer
from app.api.v1.admin_catalogue import citation
from app.engines.rules import describe
from app.engines.rules.models import Condition
from app.models import AdminUser, MerchantOffer
from app.repositories.offers import compatible_ids
from app.schemas import admin as s
from app.services.admin import offers

router = APIRouter(prefix="/admin/offers", tags=["admin"])
_conditions: TypeAdapter[tuple[Condition, ...]] = TypeAdapter(tuple[Condition, ...])


def _describe(db: Session, admin: AdminUser, rows: list[MerchantOffer]) -> list[s.AdminOffer]:
    compatible = compatible_ids(db, [row.id for row in rows])
    may_review = bool({"REVIEWER", "SUPERADMIN"} & set(admin.roles))
    result = []
    for row in rows:
        conditions = _conditions.validate_python(row.conditions)
        author = db.get(AdminUser, row.created_by)
        others = [db.get(MerchantOffer, other) for other in sorted(compatible.get(row.id, ()))]
        result.append(
            s.AdminOffer(
                id=row.id, title=row.title, offer_type=row.offer_type, value_type=row.value_type,
                merchant_slug=row.merchant.slug if row.merchant else None,
                merchant_name=row.merchant.name if row.merchant else None,
                value=row.value, max_benefit=row.max_benefit, conditions=conditions,
                condition_texts=[describe.condition(c) for c in conditions],
                once_per_card=row.once_per_card, card_rewards_policy=row.card_rewards_policy,
                first_day=row.first_day, last_day=row.last_day, posting_lag_days=row.posting_lag_days,
                status=row.status, rejection_reason=row.rejection_reason, is_demo=row.is_demo,
                author=author.display_name if author else "", is_mine=row.created_by == admin.id,
                can_review=may_review and row.created_by != admin.id,
                citation=citation(row.citation) if row.citation else None,
                combines_with=[s.CompatibleOffer(id=o.id, title=o.title) for o in others if o],
            )
        )  # fmt: skip
    return result


def _one(db: Session, admin: AdminUser, offer: MerchantOffer) -> s.AdminOffer:
    return _describe(db, admin, [offer])[0]


@router.get("")
def list_offers(admin: CurrentAdmin, db: Db) -> list[s.AdminOffer]:
    return _describe(db, admin, list(offers.list_offers(db)))


@router.post("", status_code=201)
def create_offer(data: s.OfferRequest, admin: Editor, db: Db) -> s.AdminOffer:
    return _one(db, admin, offers.create(db, admin, data))


@router.get("/{offer_id}")
def read_offer(offer_id: UUID, admin: CurrentAdmin, db: Db) -> s.AdminOffer:
    return _one(db, admin, offers.get(db, offer_id))


@router.put("/{offer_id}")
def update_offer(offer_id: UUID, data: s.OfferRequest, admin: Editor, db: Db) -> s.AdminOffer:
    return _one(db, admin, offers.update(db, admin, offer_id, data))


@router.delete("/{offer_id}", status_code=204)
def delete_offer(offer_id: UUID, admin: Editor, db: Db) -> Response:
    offers.delete_draft(db, admin, offer_id)
    return Response(status_code=204)


@router.post("/{offer_id}/submit")
def submit_offer(offer_id: UUID, admin: Editor, db: Db) -> s.AdminOffer:
    return _one(db, admin, offers.submit(db, admin, offer_id))


@router.post("/{offer_id}/publish")
def publish_offer(offer_id: UUID, admin: Reviewer, db: Db) -> s.AdminOffer:
    return _one(db, admin, offers.publish(db, admin, offer_id))


@router.post("/{offer_id}/reject")
def reject_offer(offer_id: UUID, data: s.RejectRequest, admin: Reviewer, db: Db) -> s.AdminOffer:
    return _one(db, admin, offers.reject(db, admin, offer_id, data.reason))


@router.post("/{offer_id}/withdraw")
def withdraw_offer(offer_id: UUID, data: s.RejectRequest, admin: Reviewer, db: Db) -> s.AdminOffer:
    return _one(db, admin, offers.withdraw(db, admin, offer_id, data.reason))


@router.put("/{offer_id}/compatibility")
def set_compatibility(offer_id: UUID, data: s.CompatibilityRequest, admin: Reviewer, db: Db) -> s.AdminOffer:
    offers.set_compatible(db, admin, offer_id, data.other_offer_id, combine=data.combine)
    return _one(db, admin, offers.get(db, offer_id))
