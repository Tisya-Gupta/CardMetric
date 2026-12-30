"""Loads and stores card rules. The only place that translates between rows and the rule language."""

from collections.abc import Iterable, Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.hashing import jsonable
from app.core.timeutil import ist_date
from app.engines.rules import models as m
from app.models import (
    CardFeeRow,
    CardIssuer,
    CardProduct,
    CardRuleVersion,
    RedemptionOptionRow,
    RewardCapRow,
    RewardConditionRow,
    RewardRuleRow,
    RuleSetRow,
    RuleTestCaseRow,
    RuleVersionVerification,
    SourceCitation,
    TaxRate,
    UnmodelledTermRow,
)

_condition: TypeAdapter[m.Condition] = TypeAdapter(m.Condition)


def conditions_to_rows(conditions: Iterable[m.Condition]) -> list[dict[str, Any]]:
    rows = []
    for position, item in enumerate(conditions):
        params = jsonable(item)
        rows.append(
            {
                "position": position,
                "condition_type": params.pop("type"),
                "operator": "REQUIRE_NOT" if params.pop("negate") else "REQUIRE",
                "params": params,
            }
        )
    return rows


def condition_from_row(condition_type: str, operator: str, params: dict[str, Any]) -> m.Condition:
    return _condition.validate_python({**params, "type": condition_type, "negate": operator == "REQUIRE_NOT"})


def _conditions(rows: Iterable[RewardConditionRow]) -> tuple[m.Condition, ...]:
    return tuple(condition_from_row(r.condition_type, r.operator, r.params) for r in rows)


def _pick(row: Any, model: type[m.Frozen], **extra: Any) -> dict[str, Any]:
    return {name: getattr(row, name) for name in model.model_fields if hasattr(row, name)} | extra


def content_from_version(version: CardRuleVersion) -> m.RuleContent:
    earn, exclusions = [], []
    for row in version.rules:
        conditions = _conditions(row.conditions)
        if row.rule_kind == "EARN":
            cap_key = row.cap.cap_key if row.cap else None
            earn.append(m.EarnRule(**_pick(row, m.EarnRule, conditions=conditions, cap_key=cap_key)))
        else:
            exclusions.append(m.ExclusionRule(**_pick(row, m.ExclusionRule, conditions=conditions)))
    return m.RuleContent(
        points_expiry_months=version.points_expiry_months,
        earn_rules=tuple(earn),
        exclusion_rules=tuple(exclusions),
        caps=tuple(m.RewardCap(**_pick(row, m.RewardCap)) for row in version.caps),
        merchant_sets={s.set_key: tuple(s.members) for s in version.sets if s.kind == "MERCHANT"},
        mcc_sets={s.set_key: tuple(s.members) for s in version.sets if s.kind == "MCC"},
        fees=tuple(
            m.FeeRule(**_pick(r, m.FeeRule, conditions=_conditions(r.conditions))) for r in version.fees
        ),
        redemption_options=tuple(
            m.RedemptionOption(**_pick(row, m.RedemptionOption)) for row in version.redemption_options
        ),
        unmodelled_terms=tuple(
            m.UnmodelledTerm(**_pick(row, m.UnmodelledTerm)) for row in version.unmodelled_terms
        ),
        test_cases=tuple(m.TestCase(**_pick(row, m.TestCase)) for row in version.test_cases),
    )


def replace_content(db: Session, version: CardRuleVersion, content: m.RuleContent) -> None:
    """Swap a draft's whole content. The database refuses this for anything that is not a draft."""
    version.rules.clear()
    version.fees.clear()
    version.sets.clear()
    version.redemption_options.clear()
    version.unmodelled_terms.clear()
    version.test_cases.clear()
    db.flush()
    version.caps.clear()
    db.flush()

    version.points_expiry_months = content.points_expiry_months
    caps: dict[str, RewardCapRow] = {}
    for position, cap in enumerate(content.caps):
        caps[cap.cap_key] = RewardCapRow(position=position, **cap.model_dump())
    version.caps.extend(caps.values())
    for kind, sets in (("MERCHANT", content.merchant_sets), ("MCC", content.mcc_sets)):
        for key, members in sets.items():
            version.sets.append(RuleSetRow(kind=kind, set_key=key, members=list(members)))
    for position, rule in enumerate(content.earn_rules):
        values = rule.model_dump(exclude={"conditions", "cap_key"})
        version.rules.append(
            RewardRuleRow(
                position=position,
                rule_kind="EARN",
                cap=caps.get(rule.cap_key) if rule.cap_key else None,
                conditions=[RewardConditionRow(**c) for c in conditions_to_rows(rule.conditions)],
                **values,
            )
        )
    for position, exclusion in enumerate(content.exclusion_rules, start=len(content.earn_rules)):
        version.rules.append(
            RewardRuleRow(
                position=position,
                rule_kind="EXCLUSION",
                rule_key=exclusion.rule_key,
                description=exclusion.description,
                excludes_rule_keys=list(exclusion.excludes_rule_keys),
                citation_id=exclusion.citation_id,
                conditions=[RewardConditionRow(**c) for c in conditions_to_rows(exclusion.conditions)],
            )
        )
    for position, fee in enumerate(content.fees):
        version.fees.append(
            CardFeeRow(
                position=position,
                conditions=[RewardConditionRow(**c) for c in conditions_to_rows(fee.conditions)],
                **fee.model_dump(exclude={"conditions"}),
            )
        )
    for position, option in enumerate(content.redemption_options):
        version.redemption_options.append(RedemptionOptionRow(position=position, **option.model_dump()))
    for position, term in enumerate(content.unmodelled_terms):
        version.unmodelled_terms.append(UnmodelledTermRow(position=position, **term.model_dump()))
    for position, case in enumerate(content.test_cases):
        version.test_cases.append(RuleTestCaseRow(position=position, **case.model_dump()))
    db.flush()


_FULL = (
    selectinload(CardRuleVersion.caps),
    selectinload(CardRuleVersion.sets),
    selectinload(CardRuleVersion.redemption_options),
    selectinload(CardRuleVersion.unmodelled_terms),
    selectinload(CardRuleVersion.test_cases),
    selectinload(CardRuleVersion.verifications),
    selectinload(CardRuleVersion.rules).selectinload(RewardRuleRow.conditions),
    selectinload(CardRuleVersion.rules).joinedload(RewardRuleRow.cap),
    selectinload(CardRuleVersion.fees).selectinload(CardFeeRow.conditions),
)


def full_version(db: Session, version_id: UUID) -> CardRuleVersion | None:
    return db.scalar(select(CardRuleVersion).where(CardRuleVersion.id == version_id).options(*_FULL))


def last_verified_on(version: CardRuleVersion) -> date:
    moments = [v.verified_at for v in version.verifications]
    if version.published_at:
        moments.append(version.published_at)
    return ist_date(max(moments))


def to_rule_set(version: CardRuleVersion) -> m.RuleSet:
    assert version.valid_from is not None and version.content_hash is not None  # noqa: S101
    return m.RuleSet(
        version_id=version.id,
        version_number=version.version_number,
        valid_from=version.valid_from,
        valid_to=version.valid_to,
        content_hash=version.content_hash,
        last_verified_on=last_verified_on(version),
        content=content_from_version(version),
    )


def rule_sets_on(db: Session, card_product_ids: Sequence[UUID], day: date) -> dict[UUID, m.RuleSet]:
    """The published rules a bank applies on a purchase date, per card. Cards without rules are absent."""
    versions = db.scalars(
        select(CardRuleVersion)
        .where(
            CardRuleVersion.card_product_id.in_(card_product_ids),
            CardRuleVersion.status == "PUBLISHED",
            CardRuleVersion.valid_period.contains(day),
        )
        .options(*_FULL)
    )
    return {version.card_product_id: to_rule_set(version) for version in versions}


def version_known_at(db: Session, card_product_id: UUID, day: date, known_at: datetime) -> UUID | None:
    """Which version we believed applied to a date, at an earlier moment. Used for audits."""
    return db.scalar(
        select(CardRuleVersion.id).where(
            CardRuleVersion.card_product_id == card_product_id,
            CardRuleVersion.status.in_(("PUBLISHED", "SUPERSEDED")),
            CardRuleVersion.valid_period.contains(day),
            CardRuleVersion.knowledge_period.contains(known_at),
        )
    )


def current_versions(db: Session, card_product_ids: Sequence[UUID], day: date) -> dict[UUID, CardRuleVersion]:
    rows = db.scalars(
        select(CardRuleVersion)
        .where(
            CardRuleVersion.card_product_id.in_(card_product_ids),
            CardRuleVersion.status == "PUBLISHED",
            CardRuleVersion.valid_period.contains(day),
        )
        .options(selectinload(CardRuleVersion.verifications))
    )
    return {row.card_product_id: row for row in rows}


def gst_on(db: Session, day: date) -> Decimal:
    """GST as a fraction, for example 0.18. The table stores the percentage."""
    rate = db.scalar(
        select(TaxRate.rate)
        .where(TaxRate.tax_key == "GST_FINANCIAL_SERVICES", TaxRate.valid_from <= day)
        .order_by(TaxRate.valid_from.desc())
        .limit(1)
    )
    if rate is None:
        raise RuntimeError("GST rate missing: run the reference data seed")
    return rate / 100


def search_cards(db: Session, text: str, issuer: str | None) -> Sequence[CardProduct]:
    query = select(CardProduct).join(CardIssuer).where(CardProduct.status != "RETIRED")
    if issuer:
        query = query.where(CardIssuer.short_code == issuer)
    for word in text.split():
        pattern = "%" + word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        query = query.where(
            func.concat(CardIssuer.name, " ", CardProduct.name, " ", CardProduct.network).ilike(pattern)
        )
    return db.scalars(
        query.order_by(CardProduct.is_demo.desc(), CardIssuer.name, CardProduct.name).limit(100)
    ).all()


def card_by_slug(db: Session, slug: str) -> CardProduct | None:
    return db.scalar(select(CardProduct).where(CardProduct.slug == slug))


def citations(db: Session, ids: Iterable[UUID]) -> dict[UUID, SourceCitation]:
    rows = db.scalars(select(SourceCitation).where(SourceCitation.id.in_(list(ids))))
    return {row.id: row for row in rows}


def add_verification(db: Session, version_id: UUID, admin_id: UUID, at: datetime, notes: str) -> None:
    db.add(
        RuleVersionVerification(rule_version_id=version_id, verified_by=admin_id, verified_at=at, notes=notes)
    )
