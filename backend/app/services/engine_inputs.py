"""Collects what the calculation engines need: rules, shop evidence, known answers, preferences."""

from collections.abc import Mapping
from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engines.purchase.models import CapUsage, CardInput, MccEvidence
from app.engines.rules.models import RuleSet
from app.engines.valuation.engine import Preference
from app.models import CardProduct, Merchant, SourceCitation, User, UserFact
from app.schemas.cards import Source
from app.schemas.purchases import CardRef


def preference_of(user: User) -> Preference:
    return Preference.model_validate(
        {"profile": user.valuation_profile, "custom_inr_per_point": user.custom_inr_per_point}
    )


def known_facts(db: Session, user_id: UUID) -> dict[str, bool]:
    rows = db.scalars(select(UserFact).where(UserFact.user_id == user_id))
    return {f"FACT:{row.fact_key}": row.value for row in rows}


def evidence_of(merchant: Merchant | None) -> tuple[MccEvidence, ...]:
    if merchant is None:
        return ()
    rows = sorted(merchant.mcc_evidence, key=lambda e: e.mcc)
    return tuple(MccEvidence.model_validate({"mcc": e.mcc, "confidence": e.confidence}) for e in rows)


def card_input(
    product: CardProduct, rules: RuleSet | None, cap_usage: Mapping[str, CapUsage] | None = None
) -> CardInput:
    return CardInput(
        slug=product.slug, name=product.name, issuer=product.issuer.short_code, network=product.network,
        rules=rules, cap_usage=cap_usage or {},
    )  # fmt: skip


def card_ref(product: CardProduct) -> CardRef:
    return CardRef(
        slug=product.slug, name=product.name, issuer=product.issuer.name,
        issuer_code=product.issuer.short_code, network=product.network, is_demo=product.is_demo,
    )  # fmt: skip


def period_bounds(period: str, day: date, statement_day: int | None) -> tuple[date, date] | None:
    """First and last day of the limit period that contains a date. None when the cycle is unknown."""
    match period:
        case "CALENDAR_MONTH":
            return day.replace(day=1), _month_end(day.year, day.month)
        case "CALENDAR_QUARTER":
            first = 3 * ((day.month - 1) // 3) + 1
            return date(day.year, first, 1), _month_end(day.year, first + 2)
        case "CALENDAR_YEAR":
            return date(day.year, 1, 1), date(day.year, 12, 31)
    if statement_day is None:
        return None
    end = _cycle_end(day.year, day.month, statement_day)
    if day > end:
        end = _cycle_end(*_shift(day.year, day.month, 1), statement_day)
    previous = _cycle_end(*_shift(end.year, end.month, -1), statement_day)
    return date.fromordinal(previous.toordinal() + 1), end


def _shift(year: int, month: int, by: int) -> tuple[int, int]:
    index = year * 12 + month - 1 + by
    return index // 12, index % 12 + 1


def _month_end(year: int, month: int) -> date:
    year, month = _shift(year, month, 1)
    return date.fromordinal(date(year, month, 1).toordinal() - 1)


def _cycle_end(year: int, month: int, statement_day: int) -> date:
    last = _month_end(year, month)
    return last if statement_day >= last.day else date(year, month, statement_day)


def to_source(citation: SourceCitation | None) -> Source | None:
    if citation is None:
        return None
    return Source(
        title=citation.document.title, url=citation.document.url, page=citation.page,
        quote=citation.quoted_text, retrieved_on=citation.document.retrieved_at.date(),
    )  # fmt: skip
