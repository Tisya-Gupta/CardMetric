"""The life of a rule version: draft, review by a second person, publish, supersede."""

from datetime import date
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.core.hashing import content_hash
from app.core.timeutil import today_ist, utc_now
from app.engines.purchase.models import CardInput
from app.engines.purchase.rule_tests import failing_cases
from app.engines.rules.checks import citation_ids, duplicate_keys, find_problems
from app.engines.rules.models import RuleContent, RuleSet
from app.models import AdminUser, CardProduct, CardRuleVersion, Merchant
from app.repositories import knowledge
from app.services import audit, verification


class MakerChecker(Forbidden):
    code = "MAKER_CHECKER_VIOLATION"
    title = "A second person must review this. You wrote it"


class IllegalState(Conflict):
    code = "ILLEGAL_STATE_TRANSITION"


def get(db: Session, version_id: UUID, *, lock: bool = False) -> CardRuleVersion:
    if lock:
        db.execute(select(CardRuleVersion.id).where(CardRuleVersion.id == version_id).with_for_update())
    version = knowledge.full_version(db, version_id)
    if version is None:
        raise NotFound("Rule version not found")
    return version


def _require(version: CardRuleVersion, *states: str) -> None:
    if version.status not in states:
        raise IllegalState(f"This version is {version.status.replace('_', ' ').lower()}")


def _log(db: Session, admin: AdminUser, action: str, version: CardRuleVersion, **details: str) -> None:
    audit.record(
        db, action=f"RULE_VERSION.{action}", entity_type="card_rule_version", entity_id=version.id,
        actor_type="ADMIN", actor_id=admin.id,
        details={"version_number": version.version_number, "card_product_id": str(version.card_product_id), **details},
    )  # fmt: skip


def create_draft(
    db: Session,
    admin: AdminUser,
    card: CardProduct,
    *,
    change_reason: str,
    summary: str,
    clone_from: UUID | None,
) -> CardRuleVersion:
    """New draft, optionally copied. A correction must name the published version it replaces."""
    db.execute(select(CardProduct.id).where(CardProduct.id == card.id).with_for_update(of=CardProduct))
    source = get(db, clone_from) if clone_from else None
    if source and source.card_product_id != card.id:
        raise ValidationFailed("You can only copy a version of the same card")
    if change_reason == "CORRECTION" and (source is None or source.status != "PUBLISHED"):
        raise ValidationFailed("A correction must start from the published version it replaces")
    latest = db.scalar(
        select(func.max(CardRuleVersion.version_number)).where(CardRuleVersion.card_product_id == card.id)
    )
    version = CardRuleVersion(
        card_product_id=card.id,
        version_number=(latest or 0) + 1,
        change_reason=change_reason,
        change_summary=summary,
        created_by=admin.id,
        supersedes_version_id=source.id if source and change_reason == "CORRECTION" else None,
    )
    db.add(version)
    db.flush()
    if source:
        knowledge.replace_content(db, version, knowledge.content_from_version(source))
    _log(db, admin, "CREATE", version)
    db.commit()
    return get(db, version.id)


def save_content(db: Session, admin: AdminUser, version_id: UUID, content: RuleContent) -> CardRuleVersion:
    version = get(db, version_id, lock=True)
    _require(version, "DRAFT")
    _refuse(duplicate_keys(content))
    known = knowledge.citations(db, citation_ids(content))
    if missing := citation_ids(content) - set(known):
        raise ValidationFailed(f"Unknown citation: {missing.pop()}")
    knowledge.replace_content(db, version, content)
    # Whoever last edited the content is its author, so they cannot be the one who approves it.
    version.created_by = admin.id
    _log(db, admin, "EDIT", version)
    db.commit()
    db.expire_all()
    return get(db, version_id)


def _failed_examples(card: CardProduct, content: RuleContent) -> list[dict[str, str]]:
    today = today_ist()
    trial = RuleSet(
        version_id=card.id, version_number=0, valid_from=today, valid_to=None, content_hash="",
        last_verified_on=today, content=content,
    )  # fmt: skip
    test_card = CardInput(
        slug=card.slug, name=card.name, issuer=card.issuer.short_code, network=card.network, rules=trial
    )
    return failing_cases(content, trial, test_card, today)


def problems(db: Session, card: CardProduct, content: RuleContent) -> list[dict[str, str]]:
    found = find_problems(content)
    if not found:
        found = _failed_examples(card, content)
    for citation in knowledge.citations(db, citation_ids(content)).values():
        if not citation.quote_verified and not citation.reviewer_note:
            quote = citation.quoted_text[:60]
            found.append({"where": "citations", "message": f"Quote not found in its document: “{quote}”"})
    slugs = {slug for members in content.merchant_sets.values() for slug in members}
    if slugs:
        existing = set(db.scalars(select(Merchant.slug).where(Merchant.slug.in_(slugs))))
        for slug in sorted(slugs - existing):
            found.append({"where": "merchant_sets", "message": f"Unknown merchant '{slug}'"})
    return found


def _refuse(found: list[dict[str, str]]) -> None:
    if found:
        raise ValidationFailed(
            "Fix these problems first",
            code="RULE_PROBLEMS",
            errors=[{"field": p["where"], "message": p["message"]} for p in found],
        )


def _refuse_problems(db: Session, version: CardRuleVersion) -> RuleContent:
    content = knowledge.content_from_version(version)
    _refuse(problems(db, version.card_product, content))
    return content


def submit(db: Session, admin: AdminUser, version_id: UUID) -> CardRuleVersion:
    version = get(db, version_id, lock=True)
    _require(version, "DRAFT")
    _refuse_problems(db, version)
    version.status, version.rejection_reason = "IN_REVIEW", None
    _log(db, admin, "SUBMIT", version)
    db.commit()
    return version


def approve(db: Session, admin: AdminUser, version_id: UUID) -> CardRuleVersion:
    version = get(db, version_id, lock=True)
    _require(version, "IN_REVIEW")
    if version.created_by == admin.id:
        raise MakerChecker()
    version.status, version.reviewed_by = "APPROVED", admin.id
    _log(db, admin, "APPROVE", version)
    db.commit()
    return version


def reject(db: Session, admin: AdminUser, version_id: UUID, reason: str) -> CardRuleVersion:
    version = get(db, version_id, lock=True)
    _require(version, "IN_REVIEW", "APPROVED")
    version.status, version.rejection_reason, version.reviewed_by = "DRAFT", reason, None
    _log(db, admin, "REJECT", version, reason=reason)
    db.commit()
    return version


def publish(
    db: Session, admin: AdminUser, version_id: UUID, *, valid_from: date | None, valid_to: date | None = None
) -> CardRuleVersion:
    """Make a version usable in calculations.

    An issuer change closes the previous open version on the new start date. A correction keeps the
    dates of the version it replaces and marks that one superseded. Nothing published is ever edited.
    """
    version = get(db, version_id, lock=True)
    _require(version, "APPROVED")
    if version.created_by == admin.id:
        raise MakerChecker()
    db.execute(select(CardProduct.id).where(CardProduct.id == version.card_product_id).with_for_update())
    content = _refuse_problems(db, version)
    now = utc_now()

    if version.change_reason == "CORRECTION":
        replaced = get(db, version.supersedes_version_id) if version.supersedes_version_id else None
        if replaced is None or replaced.status != "PUBLISHED":
            raise IllegalState("The version this corrects is no longer published")
        valid_from, valid_to = replaced.valid_from, replaced.valid_to
        replaced.status, replaced.superseded_at = "SUPERSEDED", now
    else:
        if valid_from is None:
            raise ValidationFailed(
                errors=[{"field": "valid_from", "message": "Enter the first day these rules apply"}]
            )
        open_version = db.scalar(
            select(CardRuleVersion).where(
                CardRuleVersion.card_product_id == version.card_product_id,
                CardRuleVersion.status == "PUBLISHED",
                CardRuleVersion.valid_to.is_(None),
                CardRuleVersion.valid_from < valid_from,
            )
        )
        if open_version:
            open_version.valid_to = valid_from
    db.flush()

    version.valid_from, version.valid_to = valid_from, valid_to
    version.content_hash = content_hash(content)
    version.status, version.published_at, version.published_by = "PUBLISHED", now, admin.id
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if "no_overlapping_published" in str(exc.orig):
            raise Conflict(
                "Another published version already covers these dates", code="OVERLAPPING_VALIDITY"
            ) from exc
        if "valid_order" in str(exc.orig):
            raise ValidationFailed(
                errors=[{"field": "valid_to", "message": "Must be after the first day"}]
            ) from exc
        raise
    _log(db, admin, "PUBLISH", version, valid_from=str(valid_from), content_hash=version.content_hash)
    if valid_from and valid_from <= today_ist():
        db.expire_all()
        verification.apply_new_rules(db, version.card_product_id, valid_from, valid_to)
    db.commit()
    db.expire_all()
    return get(db, version_id)


def reverify(db: Session, admin: AdminUser, version_id: UUID, notes: str) -> CardRuleVersion:
    version = get(db, version_id)
    _require(version, "PUBLISHED")
    knowledge.add_verification(db, version_id, admin.id, utc_now(), notes)
    _log(db, admin, "REVERIFY", version)
    db.commit()
    db.expire_all()
    return get(db, version_id)


def delete_draft(db: Session, admin: AdminUser, version_id: UUID) -> None:
    version = get(db, version_id, lock=True)
    _require(version, "DRAFT")
    _log(db, admin, "DELETE_DRAFT", version)
    db.delete(version)
    db.commit()


def changed_keys(old: RuleContent | None, new: RuleContent) -> list[dict[str, str]]:
    """What a reviewer needs to look at: items added, removed or changed since the previous version."""
    if old is None:
        return []
    groups = {
        "Earning rule": ("earn_rules", "rule_key"),
        "Exclusion": ("exclusion_rules", "rule_key"),
        "Cap": ("caps", "cap_key"),
        "Fee": ("fees", "fee_key"),
        "Redemption option": ("redemption_options", "option_key"),
        "Test calculation": ("test_cases", "case_key"),
    }
    changes = []
    for label, (attribute, key) in groups.items():
        before = {getattr(i, key): i.model_dump(exclude={"citation_id"}) for i in getattr(old, attribute)}
        after = {getattr(i, key): i.model_dump(exclude={"citation_id"}) for i in getattr(new, attribute)}
        for name in sorted(before.keys() | after.keys()):
            if name not in before:
                changes.append({"kind": "ADDED", "item": label, "key": name, "detail": ""})
            elif name not in after:
                changes.append({"kind": "REMOVED", "item": label, "key": name, "detail": ""})
            elif before[name] != after[name]:
                fields = [f for f in after[name] if before[name][f] != after[name][f]]
                changes.append({"kind": "CHANGED", "item": label, "key": name, "detail": ", ".join(fields)})
    for label, attribute in (("Merchant list", "merchant_sets"), ("MCC list", "mcc_sets")):
        before_sets, after_sets = getattr(old, attribute), getattr(new, attribute)
        for name in sorted(before_sets.keys() | after_sets.keys()):
            if before_sets.get(name) != after_sets.get(name):
                changes.append({"kind": "CHANGED", "item": label, "key": name, "detail": "members"})
    return changes
