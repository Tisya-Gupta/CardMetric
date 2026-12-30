from collections.abc import Sequence
from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound
from app.core.timeutil import today_ist, utc_now
from app.engines.rules import describe
from app.engines.rules.checks import citation_ids
from app.engines.rules.models import RuleContent
from app.models import CardProduct, CardRuleVersion, Merchant, User, UserCard
from app.repositories import knowledge
from app.schemas import cards as s

STALE_AFTER_DAYS = 90


def verification(version: CardRuleVersion | None, today: date) -> s.Verification:
    if version is None:
        return s.Verification(state="NOT_VERIFIED")
    verified_on = knowledge.last_verified_on(version)
    age = (today - verified_on).days
    return s.Verification(
        state="STALE" if age > STALE_AFTER_DAYS else "VERIFIED",
        last_verified_on=verified_on,
        days_since_verified=age,
        version_number=version.version_number,
        valid_from=version.valid_from,
    )


def card_summary(card: CardProduct, version: CardRuleVersion | None, today: date) -> s.CardSummary:
    return s.CardSummary(
        slug=card.slug, name=card.name, issuer=card.issuer.name, issuer_code=card.issuer.short_code,
        network=card.network, summary=card.summary, is_demo=card.is_demo, status=card.status,
        verification=verification(version, today),
    )  # fmt: skip


def search(db: Session, user: User, text: str, issuer: str | None) -> list[s.CatalogueItem]:
    today = today_ist()
    cards = knowledge.search_cards(db, text, issuer)
    versions = knowledge.current_versions(db, [c.id for c in cards], today)
    held = {c.card_product_id: c.id for c in active_cards(db, user.id)}
    return [
        s.CatalogueItem(
            **card_summary(card, versions.get(card.id), today).model_dump(), held_card_id=held.get(card.id)
        )
        for card in cards
    ]


def merchant_names(db: Session, content: RuleContent) -> dict[str, str]:
    slugs = {slug for members in content.merchant_sets.values() for slug in members}
    rows = db.execute(select(Merchant.slug, Merchant.name).where(Merchant.slug.in_(slugs)))
    return {slug: name for slug, name in rows}


def describe_content(db: Session, content: RuleContent) -> s.CardTerms:
    names = merchant_names(db, content)
    caps = {cap.cap_key: cap for cap in content.caps}
    cited = knowledge.citations(db, citation_ids(content))

    def source(citation_id: UUID | None) -> s.Source | None:
        citation = cited.get(citation_id) if citation_id else None
        if citation is None:
            return None
        return s.Source(
            title=citation.document.title, url=citation.document.url, page=citation.page,
            quote=citation.quoted_text, retrieved_on=citation.document.retrieved_at.date(),
        )  # fmt: skip

    def conditions(items) -> list[str]:
        return [describe.condition(c, content, names) for c in items]

    return s.CardTerms(
        earning=[
            s.EarningTerm(
                key=r.rule_key,
                description=r.description,
                rate=describe.rate(r),
                conditions=conditions(r.conditions),
                cap=describe.cap(caps[r.cap_key], r.reward_unit) if r.cap_key in caps else None,
                minimum=r.min_txn_amount,
                source=source(r.citation_id),
            )
            for r in content.earn_rules
        ],
        exclusions=[
            s.Term(
                key=r.rule_key,
                description=r.description,
                conditions=conditions(r.conditions),
                source=source(r.citation_id),
            )
            for r in content.exclusion_rules
        ],
        fees=[
            s.Term(
                key=f.fee_key,
                description=describe.fee(f),
                conditions=conditions(f.conditions),
                source=source(f.citation_id),
            )
            for f in content.fees
        ],
        redemptions=[
            s.RedemptionTerm(
                key=o.option_key,
                label=o.label,
                inr_per_point=o.inr_per_point,
                is_upper_bound=o.is_upper_bound,
                availability=o.availability,
                restrictions=o.restrictions,
                source=source(o.citation_id),
            )
            for o in content.redemption_options
        ],
        not_modelled=[t.description for t in content.unmodelled_terms],
        points_expiry_months=content.points_expiry_months,
    )


def details(db: Session, user: User, slug: str) -> s.CardDetails:
    card = knowledge.card_by_slug(db, slug)
    if card is None:
        raise NotFound("Card not found")
    today = today_ist()
    current = knowledge.current_versions(db, [card.id], today).get(card.id)
    version = knowledge.full_version(db, current.id) if current else None
    history = db.scalars(
        select(CardRuleVersion)
        .where(CardRuleVersion.card_product_id == card.id, CardRuleVersion.status == "PUBLISHED")
        .order_by(CardRuleVersion.valid_from.desc())
    )
    held = next((c for c in active_cards(db, user.id) if c.card_product_id == card.id), None)
    return s.CardDetails(
        **card_summary(card, current, today).model_dump(),
        held_card_id=held.id if held else None,
        official_product_url=card.official_product_url,
        official_terms_url=card.official_terms_url,
        terms=describe_content(db, knowledge.content_from_version(version)) if version else None,
        history=[
            s.VersionSummary(
                version_number=v.version_number,
                valid_from=v.valid_from,
                valid_to=v.valid_to,
                change_summary=v.change_summary,
            )
            for v in history
        ],
    )


def active_cards(db: Session, user_id: UUID) -> Sequence[UserCard]:
    return db.scalars(
        select(UserCard)
        .where(UserCard.user_id == user_id, UserCard.removed_at.is_(None))
        .order_by(UserCard.added_at, UserCard.id)
    ).all()


def held_card(db: Session, user_id: UUID, card_id: UUID) -> UserCard:
    card = db.scalar(select(UserCard).where(UserCard.id == card_id, UserCard.user_id == user_id))
    if card is None or card.removed_at is not None:
        raise NotFound("Card not found in your profile")
    return card


def to_user_cards(db: Session, cards: Sequence[UserCard]) -> list[s.UserCardResponse]:
    today = today_ist()
    versions = knowledge.current_versions(db, [c.card_product_id for c in cards], today)
    return [
        s.UserCardResponse(
            id=c.id,
            nickname=c.nickname,
            statement_day=c.statement_day,
            card=card_summary(c.card_product, versions.get(c.card_product_id), today),
        )
        for c in cards
    ]


def add_card(db: Session, user: User, data: s.AddCardRequest) -> UserCard:
    product = knowledge.card_by_slug(db, data.card_slug)
    if product is None or product.status == "RETIRED":
        raise NotFound("Card not found")
    if any(c.card_product_id == product.id for c in active_cards(db, user.id)):
        raise Conflict("This card is already in your profile")
    card = UserCard(
        user_id=user.id, card_product_id=product.id, nickname=data.nickname, statement_day=data.statement_day
    )
    card.card_product = product
    user.onboarded_at = user.onboarded_at or utc_now()
    db.add(card)
    db.commit()
    return card


def remove_card(db: Session, user: User, card_id: UUID) -> None:
    """Past purchases still point at the card, so it is hidden rather than deleted."""
    held_card(db, user.id, card_id).removed_at = utc_now()
    db.commit()
