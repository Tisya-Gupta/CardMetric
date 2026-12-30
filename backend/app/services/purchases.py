"""Runs a purchase comparison, stores it with its calculation steps, and reads it back."""

from collections.abc import Collection, Mapping, Sequence
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID, uuid5

from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased, selectinload

from app.core.errors import Conflict, NotFound, ValidationFailed, field_error
from app.core.hashing import content_hash, jsonable
from app.core.timeutil import today_ist
from app.engines.purchase import explain
from app.engines.purchase.models import (
    ENGINE_VERSION,
    CapUsage,
    CardInput,
    Offer,
    Option,
    Outcome,
    Purchase,
)
from app.engines.purchase.optimizer import optimise
from app.engines.rules import describe
from app.engines.rules.models import CardIn, RuleSet
from app.models import (
    CalculationTrace,
    CardRuleVersion,
    Merchant,
    PurchaseOption,
    PurchaseScenario,
    SpendCategory,
    User,
    UserCard,
)
from app.repositories import knowledge, merchants, offers
from app.schemas import purchases as s
from app.services import accounts, catalogue, engine_inputs, narration, recorded_usage
from app.services.valuation import redemption_values

MAX_CARDS = 10
USER_OFFER_NAMESPACE = UUID("5f0c8f5e-6f0a-4c57-9a0f-2f6f3d1f7b11")
DISCLAIMER = (
    "An estimate from published card terms and what you told us. Your bank decides the final rewards."
)


class NoCards(ValidationFailed):
    code = "NO_CARDS"
    title = "Add a card first"


def _choose_cards(db: Session, user: User, card_ids: Sequence[UUID] | None) -> list[UserCard]:
    held = catalogue.active_cards(db, user.id)
    if not held:
        raise NoCards()
    if card_ids is None:
        if len(held) > MAX_CARDS:
            raise field_error("card_ids", f"Choose up to {MAX_CARDS} cards")
        return list(held)
    wanted = set(card_ids)
    if wanted - {card.id for card in held}:
        raise NotFound("Card not found in your profile")
    return [card for card in held if card.id in wanted]


def _checkout_offer(data: s.CheckoutOfferIn, cards: Sequence[UserCard]) -> Offer:
    conditions: tuple[CardIn, ...] = ()
    if data.card_id:
        card = next((c for c in cards if c.id == data.card_id), None)
        if card is None:
            raise field_error("checkout_offer.card_id", "Choose one of the cards you are comparing")
        conditions = (CardIn(cards=(card.card_product.slug,)),)
    return Offer(
        id=uuid5(USER_OFFER_NAMESPACE, content_hash(data)),
        title="Offer you saw at checkout",
        offer_type=data.kind,
        value_type="FLAT",
        value=data.amount,
        conditions=conditions,
        origin="USER",
    )


def limit_usage(
    db: Session, cards: Sequence[UserCard], rules: Mapping[UUID, RuleSet], day: date,
    stated: Sequence[s.CapUsageIn],
) -> dict[UUID, dict[str, CapUsage]]:  # fmt: skip
    """What the user stated wins. Otherwise we count recorded purchases and mark that as unconfirmed."""
    usage = {
        card.id: recorded_usage.cap_usage(db, card, rules[card.card_product_id], day)
        for card in cards
        if card.card_product_id in rules
    }
    for item in stated:
        if item.card_id not in usage:
            raise field_error("cap_usage", "This card is not part of the comparison")
        usage[item.card_id][item.cap_key] = CapUsage(used=item.used, confirmed=True)
    return usage


def compare(db: Session, user: User, data: s.CompareRequest) -> PurchaseScenario:
    today = today_ist()
    if not today - timedelta(days=365) <= data.purchase_date <= today + timedelta(days=90):
        raise field_error("purchase_date", "Choose a date from the past year up to 90 days ahead")
    if data.checkout_offer and data.checkout_offer.amount > data.amount:
        raise field_error("checkout_offer.amount", "This is more than the price")
    return _run(db, user, data, answers={}, parent=None)


def answer(db: Session, user: User, scenario_id: UUID, answers: dict[str, bool]) -> PurchaseScenario:
    """Answers create a new comparison linked to the old one, which stays as it was."""
    parent = get(db, user, scenario_id)
    askable = {
        item.key
        for row in parent.options
        if (option := stored(row))
        for item in option.assumptions
        if item.key
    }
    if unknown := set(answers) - askable:
        raise field_error("answers", f"This comparison does not depend on {sorted(unknown)[0]}")
    for key, value in answers.items():
        if key.startswith("FACT:"):
            accounts.set_fact(db, user.id, key.removeprefix("FACT:"), value)
    request = s.CompareRequest.model_validate(parent.inputs["request"])
    held = {card.id for card in catalogue.active_cards(db, user.id)}
    remaining = [card_id for card_id in request.card_ids or [] if card_id in held]
    if not remaining:
        raise Conflict("The cards of this comparison are no longer in your profile")
    cap_usage = [item for item in request.cap_usage if item.card_id in held]
    request = request.model_copy(update={"card_ids": remaining, "cap_usage": cap_usage})
    return _run(db, user, request, answers={**parent.inputs["answers"], **answers}, parent=parent)


def _run(
    db: Session, user: User, data: s.CompareRequest, *, answers: dict[str, bool],
    parent: PurchaseScenario | None,
) -> PurchaseScenario:  # fmt: skip
    cards = _choose_cards(db, user, data.card_ids)
    category = db.get(SpendCategory, data.category)
    if category is None:
        raise field_error("category", "Choose a category from the list")
    merchant = find_merchant(db, data.merchant_slug, data.merchant_name)
    day = data.purchase_date
    rules = knowledge.rule_sets_on(db, [c.card_product_id for c in cards], day)
    usage = limit_usage(db, cards, rules, day, data.cap_usage)
    available = offers.published_on(db, merchant.id if merchant else None, day)
    if data.checkout_offer:
        available.append(_checkout_offer(data.checkout_offer, cards))

    purchase = Purchase(
        amount=data.amount, purchase_date=day, merchant_slug=merchant.slug if merchant else None,
        category=category.key, channel=data.channel, txn_type=category.txn_type,
        payment_mode=data.payment_mode, emi_months=data.emi_months,
        mccs=engine_inputs.evidence_of(merchant),
        answers={
            **engine_inputs.known_facts(db, user.id),
            **recorded_usage.used_offers(db, cards, available),
            **answers,
        },
    )  # fmt: skip
    engine_cards = [
        engine_inputs.card_input(c.card_product, rules.get(c.card_product_id), usage.get(c.id)) for c in cards
    ]
    preference = engine_inputs.preference_of(user)
    gst = knowledge.gst_on(db, day)
    outcome = optimise(purchase, engine_cards, available, preference, gst, today_ist())

    request = data.model_copy(update={"card_ids": [c.id for c in cards]})
    inputs = {
        "request": request.model_dump(mode="json"), "answers": answers, "purchase": jsonable(purchase),
        "preference": jsonable(preference), "gst": jsonable(gst),
        "offers": [str(o.id) for o in available if o.origin == "PUBLISHED"],
        "cap_usage": {c.slug: jsonable(c.cap_usage) for c in engine_cards},
        "rules": {c.slug: c.rules.content_hash for c in engine_cards if c.rules},
    }  # fmt: skip
    scenario = PurchaseScenario(
        user_id=user.id, parent_id=parent.id if parent else None, product=data.product,
        merchant_id=merchant.id if merchant else None,
        merchant_name=merchant.name if merchant else data.merchant_name,
        category=category.key, amount=data.amount, purchase_date=day, channel=data.channel,
        payment_mode=data.payment_mode, emi_months=data.emi_months, inputs=inputs,
        input_hash=content_hash(inputs), engine_version=ENGINE_VERSION,
        rankings=jsonable(outcome.rankings), questions=jsonable(outcome.questions),
    )  # fmt: skip
    scenario.options = _option_rows(user, cards, engine_cards, outcome)
    db.add(scenario)
    db.commit()
    db.expire_all()
    return get(db, user, scenario.id)


def find_merchant(db: Session, slug: str | None, name: str | None) -> Merchant | None:
    if slug:
        merchant = merchants.by_slug(db, slug)
        if merchant is None:
            raise field_error("merchant_slug", "Unknown shop")
        return merchant
    return merchants.by_name(db, name or "")


def _option_rows(
    user: User, cards: Sequence[UserCard], inputs: Sequence[CardInput], outcome: Outcome
) -> list[PurchaseOption]:
    by_slug = {card.card_product.slug: card for card in cards}
    rules = {card.slug: card.rules for card in inputs}
    rows = []
    for position, option in enumerate(outcome.options):
        card, rule_set = by_slug[option.card_slug], rules[option.card_slug]
        row = PurchaseOption(
            position=position, option_key=option.key, card_product_id=card.card_product_id,
            user_card_id=card.id, rule_version_id=rule_set.version_id if rule_set else None,
            status=option.status, reason=option.reason,
            offers=[
                {"id": str(i), "title": t}
                for i, t in zip(option.offer_ids, option.offer_titles, strict=True)
            ],
        )  # fmt: skip
        if option.modes:
            modes = option.modes
            row.confidence = option.confidence
            row.amount_payable = option.expected.payable
            row.reward_value = option.expected.reward_value
            row.effective_cost = option.expected.effective_cost
            row.effective_cost_worst = max(m.effective_cost for m in modes.values())
            row.effective_cost_best = min(m.effective_cost for m in modes.values())
            row.points = option.expected.points
            trace = jsonable(option)
            row.calculation = CalculationTrace(
                user_id=user.id, engine_version=ENGINE_VERSION, trace=trace, trace_hash=content_hash(trace)
            )
        rows.append(row)
    return rows


# --- Reading ----------------------------------------------------------------------------------------


def stored(row: PurchaseOption) -> Option | None:
    return Option.model_validate(row.calculation.trace) if row.calculation else None


def get(db: Session, user: User, scenario_id: UUID) -> PurchaseScenario:
    scenario = db.scalar(
        select(PurchaseScenario)
        .where(PurchaseScenario.id == scenario_id, PurchaseScenario.user_id == user.id)
        .options(selectinload(PurchaseScenario.options).selectinload(PurchaseOption.calculation))
    )
    if scenario is None:
        raise NotFound("Comparison not found")
    return scenario


def _option_response(row: PurchaseOption, option: Option, published: Collection[str]) -> s.OptionResponse:
    result = option.expected
    costs = [mode.effective_cost for mode in option.modes.values()]
    return s.OptionResponse(
        id=row.id, user_card_id=row.user_card_id, card=engine_inputs.card_ref(row.card_product),
        confidence=option.confidence, is_uncertain=option.status == "UNCERTAIN",
        offers=list(option.offer_titles), published_offers=[
            s.OfferRef(id=i, title=t)
            for i, t in zip(option.offer_ids, option.offer_titles, strict=True)
            if str(i) in published
        ],
        amount_payable=result.payable,
        instant_discount=result.instant_discount, amount_after_discount=result.charged, card_fees=result.fees_at_payment, emi_extra=result.emi_extra,
        points=result.points, points_value=result.points_value,
        points_valued_as=result.valuation.label if result.valuation else None,
        cashback=result.cashback, store_balance=result.merchant_balance, posted_offers=result.posted_offers,
        reward_value=result.reward_value, effective_cost=result.effective_cost,
        effective_cost_low=min(costs), effective_cost_high=max(costs),
        assumptions=[
            s.AssumptionResponse(text=a.text, key=a.key, question=a.question) for a in option.assumptions
        ],
        notes=list(option.notes),
        rejected_offers=[
            s.RejectedOfferResponse(title=r.title, reason=r.reason) for r in option.rejected_offers
        ],
    )  # fmt: skip


def describe_scenario(db: Session, scenario: PurchaseScenario) -> s.ScenarioResponse:
    options, not_compared, ids, names = [], [], {}, {}
    for row in scenario.options:
        names[row.card_product.slug] = row.card_product.name
        if option := stored(row):
            options.append(_option_response(row, option, scenario.inputs["offers"]))
            ids[row.option_key] = row.id
        else:
            reason = explain.REASONS.get(row.reason or "", "This card can't be compared.")
            not_compared.append(s.NotCompared(card=engine_inputs.card_ref(row.card_product), reason=reason))
    rankings = {
        name: s.RankingResponse(
            option_ids=[ids[key] for key in ranking["option_keys"]],
            practically_equal=ranking["practically_equal"],
        )
        for name, ranking in scenario.rankings.items()
    }
    newer = db.scalar(select(func.count()).where(PurchaseScenario.parent_id == scenario.id))
    merchant = db.get(Merchant, scenario.merchant_id) if scenario.merchant_id else None
    category = db.get(SpendCategory, scenario.category)
    return s.ScenarioResponse(
        id=scenario.id, created_at=scenario.created_at, product=scenario.product,
        merchant_slug=merchant.slug if merchant else None, merchant_name=scenario.merchant_name,
        category=scenario.category, category_label=category.label if category else scenario.category,
        amount=scenario.amount, purchase_date=scenario.purchase_date, channel=scenario.channel,
        payment_mode=scenario.payment_mode, emi_months=scenario.emi_months, options=options,
        not_compared=not_compared, rankings=s.RankingsResponse(**rankings),
        questions=[
            s.QuestionResponse(
                key=q["key"], text=q["text"], if_answer=q["if_answer"],
                winner_becomes=names.get(q["winner_becomes"], q["winner_becomes"]),
            )
            for q in scenario.questions
        ],
        verified_offers_found=len(scenario.inputs["offers"]),
        valuation_profile=scenario.inputs["preference"]["profile"], is_latest=not newer,
    )  # fmt: skip


def history(db: Session, user: User, before: UUID | None, limit: int) -> s.ScenarioPage:
    """Latest version of each comparison, newest first."""
    child = aliased(PurchaseScenario)
    query = (
        select(PurchaseScenario)
        .where(
            PurchaseScenario.user_id == user.id,
            ~select(child.id).where(child.parent_id == PurchaseScenario.id).exists(),
        )
        .order_by(PurchaseScenario.id.desc())
        .options(selectinload(PurchaseScenario.options))
        .limit(limit + 1)
    )
    if before:
        query = query.where(PurchaseScenario.id < before)
    rows = list(db.scalars(query))
    labels = {c.key: c.label for c in merchants.categories(db)}
    items = []
    for row in rows[:limit]:
        order = row.rankings["lowest_effective_cost"]["option_keys"]
        best = next((o for o in row.options if order and o.option_key == order[0]), None)
        items.append(
            s.ScenarioSummary(
                id=row.id, created_at=row.created_at, product=row.product, merchant_name=row.merchant_name,
                category_label=labels.get(row.category, row.category), amount=row.amount,
                purchase_date=row.purchase_date, best_card=best.card_product.name if best else None,
                best_effective_cost=best.effective_cost if best else None, cards_compared=len(order),
            )
        )  # fmt: skip
    return s.ScenarioPage(items=items, next_before=items[-1].id if len(rows) > limit else None)


# --- Explanation ------------------------------------------------------------------------------------


def _option_row(scenario: PurchaseScenario, option_id: UUID) -> tuple[PurchaseOption, Option]:
    row = next((o for o in scenario.options if o.id == option_id), None)
    option = stored(row) if row else None
    if row is None or option is None:
        raise NotFound("Result not found")
    return row, option


def _summary(row: PurchaseOption, option: Option) -> list[str]:
    return explain.summary(option, row.card_product.name)


def explanation(db: Session, user: User, scenario_id: UUID, option_id: UUID) -> s.ExplanationResponse:
    scenario = get(db, user, scenario_id)
    row, option = _option_row(scenario, option_id)
    result = option.expected
    version = db.get(CardRuleVersion, row.rule_version_id)
    assert version is not None and version.valid_from is not None  # noqa: S101
    cited = {step.citation_id for step in result.steps if step.citation_id}
    rated = result.valuation.rated if result.valuation else ()
    cited |= {r.option.citation_id for r in rated if r.option.citation_id}
    citations = knowledge.citations(db, cited)

    def source(citation_id: UUID | None):
        return engine_inputs.to_source(citations.get(citation_id) if citation_id else None)

    return s.ExplanationResponse(
        option=_option_response(row, option, scenario.inputs["offers"]), scenario_id=scenario.id, merchant_name=scenario.merchant_name,
        amount=scenario.amount, purchase_date=scenario.purchase_date, summary=_summary(row, option),
        reworded_summary=row.reworded_summary, can_reword=narration.is_allowed(db, user),
        steps=[
            s.StepResponse(
                kind=x.kind, title=x.title, detail=x.detail, amount=x.amount, unit=x.unit,
                source=source(x.citation_id),
            )
            for x in result.steps
        ],
        conditions=[
            s.ConditionResponse(subject=c.subject, text=c.text, result=c.result.value) for c in result.checks
        ],
        point_values=redemption_values(result.valuation, citations) if result.valuation else [],
        rules_version=version.version_number, rules_valid_from=version.valid_from,
        rules_last_verified_on=knowledge.last_verified_on(version), engine_version=scenario.engine_version,
        official_terms_url=row.card_product.official_terms_url or row.card_product.official_product_url,
        disclaimer=DISCLAIMER,
    )  # fmt: skip


def reword(db: Session, user: User, scenario_id: UUID, option_id: UUID) -> s.ExplanationResponse:
    row, option = _option_row(get(db, user, scenario_id), option_id)
    if row.reworded_summary is None:
        row.reworded_summary = narration.reword(db, user, _summary(row, option))
        db.commit()
    return explanation(db, user, scenario_id, option_id)


def limits(db: Session, user: User, day: date) -> list[s.LimitResponse]:
    cards = catalogue.active_cards(db, user.id)
    rules = knowledge.rule_sets_on(db, [c.card_product_id for c in cards], day)
    usage = limit_usage(db, cards, rules, day, [])
    found = []
    for card in cards:
        if card.card_product_id not in rules:
            continue
        content = rules[card.card_product_id].content
        for cap in content.caps:
            rule = next((r for r in content.earn_rules if r.cap_key == cap.cap_key), None)
            if rule is None:
                continue
            bounds = engine_inputs.period_bounds(cap.period, day, card.statement_day)
            in_points = cap.cap_unit == "REWARD" and rule.reward_unit == "POINTS"
            found.append(
                s.LimitResponse(
                    card_id=card.id, card_name=card.nickname or card.card_product.name, cap_key=cap.cap_key,
                    title=rule.description, limit_text=describe.cap(cap, rule.reward_unit),
                    limit=cap.cap_amount, unit="POINTS" if in_points else "INR",
                    used=usage[card.id].get(cap.cap_key, CapUsage(used=Decimal(0), confirmed=False)).used,
                    period_ends_on=bounds[1] if bounds else None,
                )
            )  # fmt: skip
    return found
