"""Decides, rarely, whether one more card would clearly pay for itself. No commercial input of any kind."""

from collections.abc import Sequence
from datetime import timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound
from app.core.hashing import content_hash, jsonable
from app.core.money import floor_whole, format_inr
from app.core.timeutil import ist_date, today_ist
from app.engines.portfolio import engine
from app.engines.portfolio.models import Advice, Context, Simulation
from app.engines.purchase.models import ENGINE_VERSION
from app.models import CardProduct, CardRecommendation, User
from app.repositories import knowledge
from app.schemas import advisor as s
from app.services import catalogue, engine_inputs, spending

MONTHS = 12
REPEAT_AFTER = timedelta(days=7)
HIDE_FOR = timedelta(days=90)
ACTIVE = ("NEW", "SAVED")
OTHERS_SHOWN = 3


def _day(value) -> str:
    return f"{value.day} {value:%B %Y}"


# --- Analysis ---------------------------------------------------------------------------------------


def analyse(db: Session, user: User) -> s.AnalysisResponse:
    # One analysis at a time per person, so that a double click stores one insight.
    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    today = today_ist()
    held = [card.card_product for card in catalogue.active_cards(db, user.id)]
    if not held:
        return s.AnalysisResponse(insight=None, needs="CARDS", message="Add the cards you hold first.")
    data = spending.basis(db, user, MONTHS)
    if data.sufficiency == "NONE":
        return s.AnalysisResponse(
            insight=None, needs="SPENDING",
            message=f"There is not enough data yet. Record at least {engine.FEW_PURCHASES} purchases, or enter "
            "what you usually spend each month.",
        )  # fmt: skip
    rules = knowledge.rule_sets_on(db, [p.id for p in held], today)
    candidates = _candidates(db, held)
    candidate_rules = knowledge.rule_sets_on(db, [p.id for p in candidates], today)
    fresh = {
        key: value
        for key, value in candidate_rules.items()
        if (today - value.last_verified_on).days <= catalogue.STALE_AFTER_DAYS
    }
    preference, answers = engine_inputs.preference_of(user), engine_inputs.known_facts(db, user.id)
    basis_hash = content_hash(
        {
            "recorded": [spend for _, spend in data.recorded], "profile": dict(data.profile),
            "held": {str(k): v.content_hash for k, v in rules.items()},
            "candidates": {str(k): v.content_hash for k, v in fresh.items()},
            "preference": preference, "answers": answers,
        }
    )  # fmt: skip
    last = db.scalar(
        select(CardRecommendation)
        .where(CardRecommendation.user_id == user.id)
        .order_by(CardRecommendation.id.desc())
        .limit(1)
    )
    if last and last.basis_hash == basis_hash and today < (again := ist_date(last.created_at) + REPEAT_AFTER):
        return s.AnalysisResponse(
            insight=None,
            message=f"Nothing changed since your analysis of {_day(ist_date(last.created_at))}. You can run it "
            f"again from {_day(again)}, or earlier if you record a purchase or change your cards.",
        )

    hidden = _hidden_cards(db, user)
    tested = {p.slug: p for p in candidates if p.id in fresh and p.id not in hidden}
    advice = engine.advise(
        data.spends,
        [engine_inputs.card_input(p, rules[p.id]) for p in held if p.id in rules],
        [engine_inputs.card_input(p, fresh[p.id]) for p in tested.values()],
        Context(day=today, gst=knowledge.gst_on(db, today)),
        preference,
        answers,
    )
    is_stale = any((today - r.last_verified_on).days > catalogue.STALE_AFTER_DAYS for r in rules.values())
    confidence = "MEDIUM" if data.sufficiency == "HIGH" and is_stale else data.sufficiency
    # A card we know nothing about can only make the present cards better. "No new card" then still holds,
    # but a suggestion would not.
    unknown = [p.name for p in held if p.id not in rules]
    if advice.outcome == "RECOMMENDED" and unknown:
        return s.AnalysisResponse(
            insight=None,
            message=f"We have no verified terms for {' and '.join(unknown)} yet. Without them we would "
            "underestimate what your cards already return, so we make no suggestion.",
        )
    if advice.outcome == "RECOMMENDED" and confidence == "LOW":
        return s.AnalysisResponse(
            insight=None, needs="SPENDING",
            message="Your few recorded purchases are not enough to suggest a card. Enter what you usually spend "
            "each month for a reliable answer.",
        )  # fmt: skip
    row = _store(db, user, advice, tested, confidence, basis_hash, data, unknown)
    if row.card_product_id:
        row.rule_version_id = fresh[row.card_product_id].version_id
    db.commit()
    return s.AnalysisResponse(insight=summary(row))


def _candidates(db: Session, held: Sequence[CardProduct]) -> Sequence[CardProduct]:
    return db.scalars(
        select(CardProduct)
        .where(CardProduct.status != "RETIRED", CardProduct.id.not_in([p.id for p in held]))
        .order_by(CardProduct.slug)
    ).all()


def _hidden_cards(db: Session, user: User) -> set[UUID | None]:
    """Cards the user dismissed as a suggestion less than 90 days ago."""
    return set(
        db.scalars(
            select(CardRecommendation.card_product_id).where(
                CardRecommendation.user_id == user.id,
                CardRecommendation.rec_type == "ADD_CARD",
                CardRecommendation.status == "DISMISSED",
                CardRecommendation.hidden_until > today_ist(),
            )
        )
    )


def _store(
    db: Session, user: User, advice: Advice, tested: dict[str, CardProduct], confidence: str, basis_hash: str,
    data: spending.Basis, unknown: Sequence[str],
) -> CardRecommendation:  # fmt: skip
    best = advice.best
    product = tested[best.card_slug] if best else None
    rec_type = "ADD_CARD" if advice.outcome == "RECOMMENDED" else "NO_CHANGE"
    status = "NEW"
    previous = db.scalars(
        select(CardRecommendation).where(
            CardRecommendation.user_id == user.id, CardRecommendation.status.in_(ACTIVE)
        )
    )
    for row in previous:
        same = row.rec_type == rec_type == "ADD_CARD" and product and row.card_product_id == product.id
        if same and row.status == "SAVED":
            status = "SAVED"
        row.status = "OUTDATED"
    db.flush()
    row = CardRecommendation(
        user_id=user.id, rec_type=rec_type, confidence=confidence, yearly_spend=advice.yearly_spend,
        current_value=advice.current_value, threshold=advice.threshold,
        net_benefit=best.net if best else None,
        breakdown={
            "notice": spending.describe_basis(data).notice
            + "".join(f" {name} is left out, because its terms are not verified yet." for name in unknown),
            "best": jsonable(best),
            "others": [
                {
                    "card": engine_inputs.card_ref(tested[item.card_slug]).model_dump(),
                    "gain": jsonable(item.gain), "fees": jsonable(item.fees.total), "net": jsonable(item.net),
                }
                for item in advice.tested[1 : 1 + OTHERS_SHOWN]
            ],
            "held": {
                card.card_product.slug: engine_inputs.card_ref(card.card_product).model_dump()
                for card in catalogue.active_cards(db, user.id)
            },
        },
        basis_hash=basis_hash, engine_version=ENGINE_VERSION, status=status,
    )  # fmt: skip
    row.card_product = product
    db.add(row)
    db.flush()
    return row


# --- Reading ----------------------------------------------------------------------------------------


def _get(db: Session, user: User, insight_id: UUID) -> CardRecommendation:
    row = db.scalar(
        select(CardRecommendation).where(
            CardRecommendation.id == insight_id, CardRecommendation.user_id == user.id
        )
    )
    if row is None:
        raise NotFound("Insight not found")
    return row


def _words(row: CardRecommendation) -> tuple[str, str]:
    """Title and text. Every number in them comes from the stored calculation."""
    if row.card_product is None or row.net_benefit is None:
        return (
            "No other card to compare",
            "Our catalogue has no other card with recently verified terms, so there is nothing to suggest.",
        )
    name = row.card_product.name
    if row.rec_type == "ADD_CARD":
        return (
            f"{name} could add about {format_inr(floor_whole(row.net_benefit))} a year",
            "This is what remains after its fees and after what your present cards would have earned.",
        )
    return (
        "You already have sufficient cards",
        "Another credit card may not provide meaningful additional benefits.",
    )


def _reason(row: CardRecommendation, best: Simulation | None) -> str:
    if best is None or row.card_product is None:
        return "We only compare cards whose terms were verified in the past 90 days."
    name, limit = row.card_product.name, format_inr(row.threshold)
    if row.rec_type == "ADD_CARD":
        return (
            f"On {format_inr(best.moved)} of your yearly spending {name} would return "
            f"{format_inr(best.earned)}. Your present cards return {format_inr(best.given_up)} on the same "
            f"spending. We only suggest a card that adds at least {limit} a year."
        )
    if best.gain <= 0:
        return (
            f"Of the cards we checked, {name} came closest, but it would not return more than your cards do."
        )
    if best.net < 0:
        return (
            f"Of the cards we checked, {name} came closest. It would return {format_inr(best.gain)} more a year, "
            f"but its fees of {format_inr(best.fees.total)} are higher than that."
        )
    return (
        f"Of the cards we checked, {name} came closest. After its fees it would add {format_inr(best.net)} a "
        f"year. We only suggest a card that adds at least {limit}."
    )


def summary(row: CardRecommendation) -> s.InsightSummary:
    title, text = _words(row)
    return s.InsightSummary.model_validate(
        {
            "id": row.id, "kind": row.rec_type, "status": row.status, "title": title, "text": text,
            "card": engine_inputs.card_ref(row.card_product) if row.card_product else None,
            "net_benefit": row.net_benefit, "confidence": row.confidence, "created_at": row.created_at,
        }
    )  # fmt: skip


def inbox(db: Session, user: User, *, dismissed: bool) -> s.InsightList:
    """Newest first. Dismissed insights are kept apart."""
    mine = select(CardRecommendation).where(CardRecommendation.user_id == user.id)
    wanted = CardRecommendation.status == "DISMISSED"
    rows = db.scalars(
        mine.where(wanted if dismissed else ~wanted).order_by(CardRecommendation.id.desc()).limit(50)
    )
    count = db.scalar(select(func.count()).select_from(mine.where(wanted).subquery())) or 0
    return s.InsightList(items=[summary(row) for row in rows], dismissed=count)


def details(db: Session, user: User, insight_id: UUID) -> s.InsightResponse:
    row = _get(db, user, insight_id)
    best = Simulation.model_validate(row.breakdown["best"]) if row.breakdown["best"] else None
    version = knowledge.full_version(db, row.rule_version_id) if row.rule_version_id else None
    labels = {key: c.label for key, c in spending.categories(db).items()}
    held = row.breakdown["held"]
    product = row.card_product
    return s.InsightResponse(
        **summary(row).model_dump(),
        reason=_reason(row, best), basis_notice=row.breakdown["notice"],
        yearly_spend=row.yearly_spend, current_value=row.current_value, threshold=row.threshold,
        earned=best.earned if best else None, given_up=best.given_up if best else None,
        elsewhere=best.gain - (best.earned - best.given_up) if best else None,
        gain=best.gain if best else None,
        fees=s.FeeBreakdown(
            annual=best.fees.annual, joining=best.fees.joining, is_waived=best.fees.is_waived,
            total=best.fees.total,
        ) if best else None,
        net_after_first_year=best.gain - best.fees.annual if best and best.fees.joining else None,
        categories=[
            s.CategoryComparison(
                category=c.category, label=labels[c.category], amount=c.amount, moved=c.moved,
                current_card=held.get(c.before_card), before=c.before, after=c.after, extra=c.after - c.before,
            )
            for c in (best.categories if best else ())
            if c.moved > 0
        ],
        conditions=_conditions(db, version) if version else [],
        other_cards=[s.TestedCard.model_validate(item) for item in row.breakdown["others"]],
        links=s.OfficialLinks(
            product_url=product.official_product_url, terms_url=product.official_terms_url
        ) if product else None,
        rules_last_verified_on=knowledge.last_verified_on(version) if version else None,
        is_held=product is not None
        and any(card.card_product_id == product.id for card in catalogue.active_cards(db, user.id)),
        dismiss_reason=row.dismiss_reason, hidden_until=row.hidden_until,
    )  # fmt: skip


def _conditions(db: Session, version) -> list[str]:
    """Limits, fees and terms we cannot calculate, in the words of the rules used at the time."""
    terms = catalogue.describe_content(db, knowledge.content_from_version(version))
    return [
        *(f"{item.description}: up to {item.cap}" for item in terms.earning if item.cap),
        *(item.description for item in terms.fees),
        *terms.not_modelled,
    ]


def feedback(db: Session, user: User, insight_id: UUID, data: s.FeedbackRequest) -> None:
    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    row = _get(db, user, insight_id)
    db.refresh(row)
    if row.status == "OUTDATED":
        raise Conflict("A newer analysis has replaced this insight")
    if data.status == "SAVED":
        _check_no_other(db, user, row)
        row.status, row.dismiss_reason, row.hidden_until = "SAVED", None, None
    else:
        row.status, row.dismiss_reason, row.hidden_until = "DISMISSED", data.reason, today_ist() + HIDE_FOR
    db.commit()


def _check_no_other(db: Session, user: User, row: CardRecommendation) -> None:
    other = db.scalar(
        select(CardRecommendation.id).where(
            CardRecommendation.user_id == user.id, CardRecommendation.id != row.id,
            CardRecommendation.rec_type == "ADD_CARD", CardRecommendation.status.in_(ACTIVE),
        )
    )  # fmt: skip
    if row.rec_type == "ADD_CARD" and other:
        raise Conflict("You already have an open suggestion for another card")
