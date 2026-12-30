"""Answers “what are my points worth?” from the verified redemption options of a card."""

from collections.abc import Mapping
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound
from app.core.timeutil import today_ist
from app.engines.purchase.optimizer import VALUATION_NOTES
from app.engines.rules.models import RuleSet
from app.engines.valuation.engine import Preference, Valuation, value_points
from app.models import CardProduct, RewardValuationRecord, SourceCitation, User
from app.repositories import knowledge
from app.schemas import purchases as s
from app.services import engine_inputs


def redemption_values(
    valuation: Valuation, citations: Mapping[UUID, SourceCitation]
) -> list[s.RedemptionValue]:
    return [
        s.RedemptionValue(
            key=r.option.option_key, label=r.option.label, net_per_point=r.net, gross_per_point=r.gross,
            fee_per_point=r.fee_per_point, value=r.net * valuation.points,
            is_chosen=r.option.option_key == valuation.option_key,
            is_upper_bound=r.option.is_upper_bound, is_estimate=r.is_estimate,
            availability=r.option.availability, restrictions=r.option.restrictions,
            minimum_points=r.option.min_points,
            source=engine_inputs.to_source(
                citations.get(r.option.citation_id) if r.option.citation_id else None
            ),
        )
        for r in valuation.rated
    ]  # fmt: skip


def current_rules(db: Session, slug: str) -> tuple[CardProduct, RuleSet]:
    card = knowledge.card_by_slug(db, slug)
    if card is None:
        raise NotFound("Card not found")
    rules = knowledge.rule_sets_on(db, [card.id], today_ist()).get(card.id)
    if rules is None:
        raise Conflict("Nobody has verified this card's terms yet", code="NO_VERIFIED_RULES")
    return card, rules


def valuate(db: Session, user: User, data: s.ValuateRequest) -> s.ValuationResponse:
    card, rules = current_rules(db, data.card_slug)
    content = rules.content
    if not any(rule.reward_unit == "POINTS" for rule in content.earn_rules):
        raise Conflict("This card pays rupees directly, so there are no points to value", code="NO_POINTS")
    preference = engine_inputs.preference_of(user)
    if data.valuation_profile:
        preference = Preference(
            profile=data.valuation_profile, custom_inr_per_point=data.custom_inr_per_point
        )
    gst = knowledge.gst_on(db, today_ist())
    result = value_points(data.points, content.redemption_options, preference, gst)
    db.add(
        RewardValuationRecord(
            user_id=user.id, card_product_id=card.id, rule_version_id=rules.version_id,
            profile=preference.profile, option_key=result.option_key, points=data.points, value=result.value,
        )
    )  # fmt: skip
    db.commit()
    ids = [o.citation_id for o in content.redemption_options if o.citation_id]
    return s.ValuationResponse(
        card=engine_inputs.card_ref(card), points=result.points, profile=preference.profile,
        value=result.value, per_point=result.per_point, valued_as=result.label, lowest=result.lowest,
        highest=result.highest, options=redemption_values(result, knowledge.citations(db, ids)),
        notes=[VALUATION_NOTES[w] for w in result.warnings if w in VALUATION_NOTES],
        points_expiry_months=content.points_expiry_months, rules_last_verified_on=rules.last_verified_on,
    )  # fmt: skip
