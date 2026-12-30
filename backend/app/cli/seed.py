"""Fill the database: `python -m app.cli.seed` for reference data, `--demo` to add fictional demo data.

Safe to run again. Demo data goes through the same draft, review and publish workflow as real data.
"""

import argparse
from copy import deepcopy
from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.cli import demo_data as demo
from app.cli import reference_data as ref
from app.core.config import get_settings
from app.core.db import get_session_factory
from app.core.timeutil import today_ist, utc_now
from app.engines.rules.models import RuleContent
from app.models import (
    AdminUser,
    CardIssuer,
    CardProduct,
    Merchant,
    MerchantAlias,
    MerchantMccEvidence,
    MerchantOffer,
    SourceDocument,
    SpendCategory,
    TaxRate,
    User,
)
from app.schemas.admin import CardRequest, IssuerRequest, OfferRequest
from app.security.passwords import hash_password
from app.services import accounts
from app.services.admin import catalogue, offers, rule_versions, sources

QUOTED = ("earn_rules", "exclusion_rules", "caps", "fees", "redemption_options", "unmodelled_terms")


def seed_reference(db: Session) -> None:
    for position, (key, label, group, txn_type) in enumerate(ref.CATEGORIES):
        values = {"label": label, "portfolio_group": group, "txn_type": txn_type, "position": position}
        statement = insert(SpendCategory).values(key=key, **values)
        db.execute(statement.on_conflict_do_update(index_elements=["key"], set_=values))
    key, rate, start = ref.GST
    if not db.scalar(select(TaxRate.id).where(TaxRate.tax_key == key, TaxRate.valid_from == start)):
        db.add(TaxRate(tax_key=key, rate=rate, valid_from=start))
    for name, slug, channel, domain, category, aliases in ref.MERCHANTS:
        if not db.scalar(select(Merchant.id).where(Merchant.slug == slug)):
            db.add(
                Merchant(
                    name=name,
                    slug=slug,
                    channel=channel,
                    primary_domain=domain,
                    default_category=category,
                    aliases=[MerchantAlias(alias=a) for a in aliases],
                )
            )
    db.commit()


def _demo_admins(db: Session) -> tuple[AdminUser, AdminUser]:
    found = []
    for email, name, roles in demo.DEMO_ADMINS:
        admin = db.scalar(select(AdminUser).where(AdminUser.email == email))
        if admin is None:
            admin = AdminUser(
                email=email, display_name=name, roles=roles, password_hash=hash_password(demo.DEMO_PASSWORD)
            )
            db.add(admin)
            db.commit()
        found.append(admin)
    return found[0], found[1]


def publish_terms(
    db: Session, editor: AdminUser, reviewer: AdminUser, card: CardProduct,
    versions: list[tuple[Any, str, str, dict[str, Any]]],
) -> None:  # fmt: skip
    """Take terms with quotes through the whole workflow. The quotes form the source document."""
    for first_day, reason, summary, terms in versions:
        terms = deepcopy(terms)
        items = [item for group in QUOTED for item in terms.get(group, [])]
        text = (
            f"{card.issuer.name} {card.name}\nFictional terms for demonstration, valid from {first_day}.\n\n"
        )
        document = sources.add_document(
            db, editor, title=f"{card.name} terms from {first_day:%d %b %Y}", url=card.official_product_url,
            issuer_id=card.issuer_id, text=text + "\n".join(i["quote"] for i in items), is_demo=card.is_demo,
        )  # fmt: skip
        for item in items:
            citation = sources.add_citation(db, editor, document, page=1, quote=item.pop("quote"))
            item["citation_id"] = str(citation.id)
        draft = rule_versions.create_draft(
            db, editor, card, change_reason=reason, summary=summary, clone_from=None
        )
        rule_versions.save_content(db, editor, draft.id, RuleContent.model_validate(terms))
        rule_versions.submit(db, editor, draft.id)
        rule_versions.approve(db, reviewer, draft.id)
        rule_versions.publish(db, reviewer, draft.id, valid_from=first_day)


def seed_demo_catalogue(db: Session) -> None:
    editor, reviewer = _demo_admins(db)
    for name, slug, channel, domain, category, mcc, confidence in demo.MERCHANTS:
        if not db.scalar(select(Merchant.id).where(Merchant.slug == slug)):
            evidence = MerchantMccEvidence(mcc=mcc, confidence=confidence, observed_on=today_ist(), notes="Demo data")  # fmt: skip
            db.add(
                Merchant(
                    name=name,
                    slug=slug,
                    channel=channel,
                    primary_domain=domain,
                    default_category=category,
                    is_demo=True,
                    mcc_evidence=[evidence],
                )
            )
    db.commit()

    issuers: dict[str, UUID] = {i.short_code: i.id for i in db.scalars(select(CardIssuer))}
    for group, is_demo in ((demo.ISSUERS, True), (demo.UNVERIFIED_ISSUERS, False)):
        for name, code, url in group:
            if code not in issuers:
                request = IssuerRequest(name=name, short_code=code, website_url=url)
                issuers[code] = catalogue.create_issuer(db, editor, request, is_demo=is_demo).id

    slugs = set(db.scalars(select(CardProduct.slug)))
    for code, name, network, summary, versions in demo.CARDS:
        if catalogue.slugify(code, name, network) in slugs:
            continue
        url = f"https://{code.lower()}-bank.example/cards/{catalogue.slugify(name)}"
        card_request = CardRequest(
            issuer_id=issuers[code], name=name, network=network, summary=summary, official_product_url=url
        )
        publish_terms(
            db, editor, reviewer, catalogue.create_card(db, editor, card_request, is_demo=True), versions
        )
    for code, name, network, url in demo.UNVERIFIED_CARDS:
        if catalogue.slugify(code, name, network) not in slugs:
            card_request = CardRequest(
                issuer_id=issuers[code], name=name, network=network, official_product_url=url
            )
            catalogue.create_card(db, editor, card_request)

    if not db.scalar(select(SourceDocument.id).where(SourceDocument.title == demo.REVISED_TERMS_TITLE)):
        document = sources.add_document(
            db, editor, title=demo.REVISED_TERMS_TITLE, url="https://dune-bank.example/cards/dineout",
            issuer_id=issuers["DUNE"], text=demo.REVISED_TERMS, is_demo=True,
        )  # fmt: skip
        sources.run_extraction(db, editor, document)


def seed_demo_offers(db: Session) -> None:
    editor, reviewer = _demo_admins(db)
    existing = set(db.scalars(select(MerchantOffer.title)))
    missing = [terms for terms in demo.OFFERS if terms["title"] not in existing]
    if not missing:
        return
    first_day, last_day = today_ist() - timedelta(days=30), today_ist() + timedelta(days=365)
    document = sources.add_document(
        db, editor, title="Bank offers at demo shops", url="https://shopkart.example/bank-offers",
        issuer_id=None, is_demo=True,
        text="Fictional offers for demonstration.\n\n" + "\n".join(terms["quote"] for terms in missing),
    )  # fmt: skip
    for terms in missing:
        values = {k: v for k, v in terms.items() if k not in ("merchant", "quote")}
        citation = sources.add_citation(db, editor, document, page=1, quote=terms["quote"])
        request = OfferRequest(
            **values, merchant_slug=terms["merchant"], citation_id=citation.id,
            first_day=first_day, last_day=last_day,
        )  # fmt: skip
        offer = offers.create(db, editor, request, is_demo=True)
        offers.submit(db, editor, offer.id)
        offers.publish(db, reviewer, offer.id)


def seed_demo_user(db: Session) -> User:
    email, name = demo.DEMO_USER
    user = accounts.find_user(db, email)
    if user is None:
        user = User(
            email=email, display_name=name, password_hash=hash_password(demo.DEMO_PASSWORD),
            email_verified_at=utc_now(),
        )  # fmt: skip
        db.add(user)
        db.flush()
        for purpose, granted in (
            ("CORE_SERVICE", True),
            ("REWARD_REMINDERS", False),
            ("AI_NARRATION", False),
        ):
            accounts.set_consent(db, user.id, purpose, granted)
        db.commit()
    return user


def seed_demo(db: Session) -> None:
    if get_settings().is_production:
        raise SystemExit("Demo data has public passwords, so it is refused in production")
    seed_demo_catalogue(db)
    seed_demo_offers(db)
    seed_demo_user(db)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="add fictional cards, shops and demo accounts")
    arguments = parser.parse_args()
    with get_session_factory()() as db:
        seed_reference(db)
        if arguments.demo:
            seed_demo(db)
    print("Reference data is ready" + (" and demo data was added" if arguments.demo else ""))


if __name__ == "__main__":
    main()
