import re
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound
from app.core.timeutil import today_ist
from app.models import AdminUser, CardIssuer, CardProduct, CardRuleVersion
from app.repositories import knowledge
from app.schemas import admin as s
from app.services import audit
from app.services.catalogue import STALE_AFTER_DAYS


def slugify(*parts: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", " ".join(parts).lower()).strip("-")[:80]


def create_issuer(
    db: Session, admin: AdminUser, data: s.IssuerRequest, *, is_demo: bool = False
) -> CardIssuer:
    issuer = CardIssuer(**data.model_dump(), is_demo=is_demo)
    db.add(issuer)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise Conflict("This issuer already exists") from exc
    audit.record(
        db, action="ISSUER.CREATE", entity_type="card_issuer", entity_id=issuer.id, actor_type="ADMIN",
        actor_id=admin.id, details={"name": issuer.name},
    )  # fmt: skip
    db.commit()
    return issuer


def get_card(db: Session, card_id: UUID) -> CardProduct:
    card = db.get(CardProduct, card_id)
    if card is None:
        raise NotFound("Card not found")
    return card


def create_card(db: Session, admin: AdminUser, data: s.CardRequest, *, is_demo: bool = False) -> CardProduct:
    issuer = db.get(CardIssuer, data.issuer_id)
    if issuer is None:
        raise NotFound("Issuer not found")
    slug = slugify(issuer.short_code, data.name, data.network)
    card = CardProduct(**data.model_dump(), slug=slug, is_demo=is_demo)
    db.add(card)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise Conflict("This card already exists") from exc
    audit.record(
        db, action="CARD.CREATE", entity_type="card_product", entity_id=card.id, actor_type="ADMIN",
        actor_id=admin.id, details={"slug": slug},
    )  # fmt: skip
    db.commit()
    db.refresh(card)
    return card


def update_card(db: Session, admin: AdminUser, card_id: UUID, data: s.CardUpdateRequest) -> CardProduct:
    card = get_card(db, card_id)
    changes = data.model_dump(exclude_none=True)
    for name, value in changes.items():
        setattr(card, name, value)
    audit.record(
        db, action="CARD.UPDATE", entity_type="card_product", entity_id=card.id, actor_type="ADMIN",
        actor_id=admin.id, details=changes,
    )  # fmt: skip
    db.commit()
    return card


def list_cards(db: Session, card_ids: list[UUID] | None = None) -> list[s.AdminCard]:
    query = select(CardProduct).join(CardIssuer).order_by(CardIssuer.name, CardProduct.name)
    if card_ids is not None:
        query = query.where(CardProduct.id.in_(card_ids))
    cards = db.scalars(query).all()
    today = today_ist()
    versions = knowledge.current_versions(db, [c.id for c in cards], today)
    result = []
    for card in cards:
        version = versions.get(card.id)
        verified = knowledge.last_verified_on(version) if version else None
        result.append(
            s.AdminCard(
                id=card.id,
                slug=card.slug,
                name=card.name,
                issuer=card.issuer.name,
                network=card.network,
                status=card.status,
                summary=card.summary,
                is_demo=card.is_demo,
                official_product_url=card.official_product_url,
                official_terms_url=card.official_terms_url,
                current_version=version.version_number if version else None,
                last_verified_on=verified,
                is_stale=bool(verified and (today - verified).days > STALE_AFTER_DAYS),
            )
        )
    return result


def card_details(db: Session, card_id: UUID) -> s.AdminCardDetails:
    get_card(db, card_id)
    versions = db.scalars(
        select(CardRuleVersion)
        .where(CardRuleVersion.card_product_id == card_id)
        .order_by(CardRuleVersion.version_number.desc())
    )
    return s.AdminCardDetails(
        **list_cards(db, [card_id])[0].model_dump(),
        versions=[s.VersionListItem.model_validate(v) for v in versions],
    )
