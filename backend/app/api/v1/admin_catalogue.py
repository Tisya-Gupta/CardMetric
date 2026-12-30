from uuid import UUID

from fastapi import APIRouter, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies.auth import CurrentAdmin, Db, Editor, Reviewer
from app.engines.rules.checks import citation_ids
from app.engines.rules.models import RuleContent
from app.models import (
    AdminUser,
    AuditLog,
    CardIssuer,
    CardProduct,
    CardRuleVersion,
    ExtractionCandidate,
    Merchant,
    MerchantOffer,
)
from app.repositories import knowledge
from app.schemas import admin as s
from app.schemas.base import Response as Body
from app.schemas.merchants import MerchantResponse
from app.services import audit
from app.services.admin import catalogue, rule_versions

router = APIRouter(prefix="/admin", tags=["admin"])


class QueueItem(Body):
    id: UUID
    card_id: UUID
    card_name: str
    version_number: int
    status: str
    change_summary: str
    author: str
    is_mine: bool


class Overview(Body):
    waiting: list[QueueItem]
    drafts: list[QueueItem]
    stale_cards: list[s.AdminCard]
    cards_without_rules: int
    published_cards: int
    pending_candidates: int
    offers_waiting: int


def _queue(db: Session, admin: AdminUser, *states: str) -> list[QueueItem]:
    rows = db.execute(
        select(CardRuleVersion, CardProduct, AdminUser)
        .join(CardProduct, CardProduct.id == CardRuleVersion.card_product_id)
        .join(AdminUser, AdminUser.id == CardRuleVersion.created_by)
        .where(CardRuleVersion.status.in_(states))
        .order_by(CardRuleVersion.created_at)
    )
    return [
        QueueItem(
            id=v.id,
            card_id=c.id,
            card_name=f"{c.issuer.name} {c.name}",
            version_number=v.version_number,
            status=v.status,
            change_summary=v.change_summary,
            author=a.display_name,
            is_mine=a.id == admin.id,
        )
        for v, c, a in rows
    ]


@router.get("/overview")
def overview(admin: CurrentAdmin, db: Db) -> Overview:
    cards = catalogue.list_cards(db)
    pending = db.scalar(
        select(func.count())
        .select_from(ExtractionCandidate)
        .where(ExtractionCandidate.review_status == "PENDING")
    )
    return Overview(
        waiting=_queue(db, admin, "IN_REVIEW", "APPROVED"),
        drafts=_queue(db, admin, "DRAFT"),
        stale_cards=[c for c in cards if c.is_stale],
        cards_without_rules=sum(c.current_version is None for c in cards),
        published_cards=sum(c.current_version is not None for c in cards),
        pending_candidates=pending or 0,
        offers_waiting=db.scalar(
            select(func.count()).select_from(MerchantOffer).where(MerchantOffer.status == "IN_REVIEW")
        )
        or 0,
    )


@router.get("/issuers")
def list_issuers(admin: CurrentAdmin, db: Db) -> list[s.AdminIssuer]:
    return [s.AdminIssuer.model_validate(i) for i in db.scalars(select(CardIssuer).order_by(CardIssuer.name))]


@router.post("/issuers", status_code=201)
def create_issuer(data: s.IssuerRequest, admin: Editor, db: Db) -> s.AdminIssuer:
    return s.AdminIssuer.model_validate(catalogue.create_issuer(db, admin, data))


@router.get("/merchants")
def list_merchants(admin: CurrentAdmin, db: Db) -> list[MerchantResponse]:
    return [MerchantResponse.model_validate(m) for m in db.scalars(select(Merchant).order_by(Merchant.name))]


@router.get("/cards")
def list_cards(admin: CurrentAdmin, db: Db) -> list[s.AdminCard]:
    return catalogue.list_cards(db)


@router.post("/cards", status_code=201)
def create_card(data: s.CardRequest, admin: Editor, db: Db) -> s.AdminCardDetails:
    return catalogue.card_details(db, catalogue.create_card(db, admin, data).id)


@router.get("/cards/{card_id}")
def read_card(card_id: UUID, admin: CurrentAdmin, db: Db) -> s.AdminCardDetails:
    return catalogue.card_details(db, card_id)


@router.patch("/cards/{card_id}")
def update_card(card_id: UUID, data: s.CardUpdateRequest, admin: Editor, db: Db) -> s.AdminCardDetails:
    catalogue.update_card(db, admin, card_id, data)
    return catalogue.card_details(db, card_id)


@router.post("/cards/{card_id}/rule-versions", status_code=201)
def create_version(card_id: UUID, data: s.CreateVersionRequest, admin: Editor, db: Db) -> s.VersionDetails:
    version = rule_versions.create_draft(
        db, admin, catalogue.get_card(db, card_id), change_reason=data.change_reason,
        summary=data.change_summary, clone_from=data.clone_from,
    )  # fmt: skip
    return describe(db, admin, version)


def _name(db: Session, admin_id: UUID | None) -> str | None:
    admin = db.get(AdminUser, admin_id) if admin_id else None
    return admin.display_name if admin else None


def describe(db: Session, admin: AdminUser, version: CardRuleVersion) -> s.VersionDetails:
    content = knowledge.content_from_version(version)
    previous_id = db.scalar(
        select(CardRuleVersion.id)
        .where(
            CardRuleVersion.card_product_id == version.card_product_id,
            CardRuleVersion.version_number < version.version_number,
            CardRuleVersion.status.in_(("PUBLISHED", "SUPERSEDED")),
        )
        .order_by(CardRuleVersion.version_number.desc())
        .limit(1)
    )
    previous = knowledge.full_version(db, previous_id) if previous_id else None
    old_content = knowledge.content_from_version(previous) if previous else None
    cited = knowledge.citations(db, citation_ids(content))
    card = catalogue.get_card(db, version.card_product_id)
    return s.VersionDetails(
        **s.VersionListItem.model_validate(version).model_dump(),
        card_id=card.id,
        card_name=f"{card.issuer.name} {card.name}",
        content=content,
        content_hash=version.content_hash,
        rejection_reason=version.rejection_reason,
        author=_name(db, version.created_by) or "",
        reviewer=_name(db, version.reviewed_by),
        can_review=version.created_by != admin.id and bool({"REVIEWER", "SUPERADMIN"} & set(admin.roles)),
        problems=[s.Problem(**p) for p in rule_versions.problems(db, card, content)]
        if version.status != "PUBLISHED"
        else [],
        changes=[s.Change.model_validate(c) for c in rule_versions.changed_keys(old_content, content)],
        citations=[citation(c) for c in cited.values()],
        last_verified_on=knowledge.last_verified_on(version) if version.published_at else None,
    )


def citation(c) -> s.CitationResponse:
    return s.CitationResponse(
        id=c.id, source_document_id=c.source_document_id, document_title=c.document.title, url=c.document.url,
        page=c.page, quoted_text=c.quoted_text, quote_verified=c.quote_verified, reviewer_note=c.reviewer_note,
    )  # fmt: skip


@router.get("/rule-versions/{version_id}")
def read_version(version_id: UUID, admin: CurrentAdmin, db: Db) -> s.VersionDetails:
    return describe(db, admin, rule_versions.get(db, version_id))


@router.put("/rule-versions/{version_id}/content")
def save_content(version_id: UUID, data: RuleContent, admin: Editor, db: Db) -> s.VersionDetails:
    return describe(db, admin, rule_versions.save_content(db, admin, version_id, data))


@router.post("/rule-versions/{version_id}/submit")
def submit(version_id: UUID, admin: Editor, db: Db) -> s.VersionDetails:
    return describe(db, admin, rule_versions.submit(db, admin, version_id))


@router.post("/rule-versions/{version_id}/approve")
def approve(version_id: UUID, admin: Reviewer, db: Db) -> s.VersionDetails:
    return describe(db, admin, rule_versions.approve(db, admin, version_id))


@router.post("/rule-versions/{version_id}/reject")
def reject(version_id: UUID, data: s.RejectRequest, admin: Reviewer, db: Db) -> s.VersionDetails:
    return describe(db, admin, rule_versions.reject(db, admin, version_id, data.reason))


@router.post("/rule-versions/{version_id}/publish")
def publish(version_id: UUID, data: s.PublishRequest, admin: Reviewer, db: Db) -> s.VersionDetails:
    version = rule_versions.publish(db, admin, version_id, valid_from=data.valid_from, valid_to=data.valid_to)
    return describe(db, admin, version)


@router.post("/rule-versions/{version_id}/verifications")
def reverify(version_id: UUID, data: s.VerifyRequest, admin: Reviewer, db: Db) -> s.VersionDetails:
    return describe(db, admin, rule_versions.reverify(db, admin, version_id, data.notes))


@router.delete("/rule-versions/{version_id}", status_code=204)
def delete_draft(version_id: UUID, admin: Editor, db: Db) -> Response:
    rule_versions.delete_draft(db, admin, version_id)
    return Response(status_code=204)


@router.get("/audit-logs")
def audit_logs(
    admin: Reviewer, db: Db, before: int | None = None, entity_type: str | None = None, limit: int = 50
) -> s.AuditPage:
    limit = min(max(limit, 1), 100)
    query = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit + 1)
    if before:
        query = query.where(AuditLog.id < before)
    if entity_type:
        query = query.where(AuditLog.entity_type == entity_type)
    rows = list(db.scalars(query))
    names = {a.id: a.display_name for a in db.scalars(select(AdminUser))}
    items = [
        s.AuditEntry(
            id=r.id,
            occurred_at=r.occurred_at,
            actor_type=r.actor_type,
            action=r.action,
            actor=names.get(r.actor_id) if r.actor_id else None,
            entity_type=r.entity_type,
            entity_id=r.entity_id,
            details=r.details,
        )
        for r in rows[:limit]
    ]
    return s.AuditPage(items=items, next_before=items[-1].id if len(rows) > limit else None)


@router.get("/audit-logs/integrity")
def audit_integrity(admin: Reviewer, db: Db) -> s.AuditIntegrity:
    checked, broken_at = audit.verify_chain(db)
    return s.AuditIntegrity(entries_checked=checked, intact=broken_at is None, first_broken_id=broken_at)
