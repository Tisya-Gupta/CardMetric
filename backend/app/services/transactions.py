"""Purchases the user recorded: saving, correcting, refunds, rewards received and the audit list."""

from collections.abc import Sequence
from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import delete, func, select, tuple_
from sqlalchemy.orm import Session, selectinload

from app.core.errors import Conflict, NotFound, field_error
from app.core.money import format_inr
from app.core.timeutil import today_ist
from app.engines.reconciliation.reconcile import words
from app.models import (
    ActualReward,
    CalculationTrace,
    Merchant,
    MerchantOffer,
    PurchaseOption,
    PurchaseScenario,
    RewardCapRow,
    RewardPrediction,
    RewardReconciliation,
    SpendCategory,
    Transaction,
    TransactionAdjustment,
    User,
    UserCard,
)
from app.repositories import knowledge, merchants
from app.schemas import transactions as s
from app.schemas.purchases import AssumptionResponse, StepResponse
from app.services import catalogue, engine_inputs, purchases, verification
from app.services.recorded_usage import current_prediction

OLDEST = timedelta(days=730)
KIND_LABELS = {
    "AT_RECOMMENDATION": "What the comparison said",
    "AT_TRANSACTION": "When you recorded the purchase",
    "REVISED_FACTS": "After you corrected the details",
    "REVISED_CAP_ALLOCATION": "After another purchase used part of the limit",
    "REVISED_ADJUSTMENT": "After a refund",
    "REVISED_RULE_CORRECTION": "After we corrected or updated the card's terms",
}
GROUPS: tuple[s.Group, ...] = ("NEEDS_ANSWER", "ASK_BANK", "OVERDUE", "AWAITING", "CHECKED", "NOT_COVERED")
_ALL = (
    selectinload(Transaction.predictions), selectinload(Transaction.reconciliations),
    selectinload(Transaction.actual_rewards), selectinload(Transaction.adjustments),
)  # fmt: skip


def get(db: Session, user: User, transaction_id: UUID) -> Transaction:
    row = db.scalar(
        select(Transaction)
        .where(Transaction.id == transaction_id, Transaction.user_id == user.id)
        .options(*_ALL)
    )
    if row is None:
        raise NotFound("Purchase not found")
    return row


def _lock(db: Session, *card_ids: UUID) -> None:
    """One change at a time per card, so that limits are shared out in a stable order."""
    db.execute(select(UserCard.id).where(UserCard.id.in_(card_ids)).order_by(UserCard.id).with_for_update())


# --- Saving -----------------------------------------------------------------------------------------


def _apply_fields(db: Session, row: Transaction, data: s.TransactionFields) -> None:
    today = today_ist()
    if data.transaction_date > today:
        raise field_error("transaction_date", "This date is in the future")
    if data.transaction_date < today - OLDEST:
        raise field_error("transaction_date", "Choose a date from the past two years")
    if data.original_price is not None and data.original_price < data.amount_charged:
        raise field_error("original_price", "This is less than the amount you paid")
    if db.get(SpendCategory, data.category) is None:
        raise field_error("category", "Choose a category from the list")
    merchant = purchases.find_merchant(db, data.merchant_slug, data.merchant_name)
    row.merchant_id = merchant.id if merchant else None
    row.merchant_name = merchant.name if merchant else data.merchant_name or ""
    for name in (
        "product", "category", "transaction_date", "amount_charged", "original_price", "channel",
        "payment_mode", "emi_months", "reported_mcc", "note",
    ):  # fmt: skip
        setattr(row, name, getattr(data, name))


def _option_for(
    scenario: PurchaseScenario, card: UserCard, offer_ids: Sequence[UUID]
) -> PurchaseOption | None:
    """The result of this card in the comparison, preferably with the offers that were used."""
    options = {
        o.option_key: o for o in scenario.options if o.user_card_id == card.id and o.trace_id is not None
    }
    ordered = [options[k] for k in scenario.rankings["lowest_effective_cost"]["option_keys"] if k in options]
    wanted = {str(i) for i in offer_ids}
    return next(
        (o for o in ordered if {x["id"] for x in o.offers} == wanted), ordered[0] if ordered else None
    )


def _check_offers(
    db: Session, scenario: PurchaseScenario | None, card: UserCard, ids: Sequence[UUID]
) -> None:
    if not ids:
        return
    shown = {
        item["id"]
        for o in (scenario.options if scenario else [])
        if o.user_card_id == card.id
        for item in o.offers
    }
    known = set(db.scalars(select(MerchantOffer.id).where(MerchantOffer.id.in_(ids))))
    if not all(str(i) in shown and i in known for i in ids):
        raise field_error("offer_ids", "This offer was not part of the comparison for this card")


def _stated_usage(db: Session, scenario: PurchaseScenario, card: UserCard) -> dict[str, str]:
    """Limits the user told us about while comparing also hold for the purchase."""
    request = scenario.inputs["request"]
    usage = {i["cap_key"]: str(i["used"]) for i in request["cap_usage"] if i["card_id"] == str(card.id)}
    prefix = f"CAP_REACHED:{card.card_product.slug}:"
    answers = {
        k.removeprefix(prefix): v for k, v in scenario.inputs["answers"].items() if k.startswith(prefix)
    }
    version = next((o.rule_version_id for o in scenario.options if o.user_card_id == card.id), None)
    if answers and version:
        limits = db.scalars(select(RewardCapRow).where(RewardCapRow.rule_version_id == version))
        for cap in limits:
            if (reached := answers.get(cap.cap_key)) is not None:
                usage[cap.cap_key] = str(cap.cap_amount) if reached else usage.get(cap.cap_key, "0")
    return usage


def record(db: Session, user: User, data: s.RecordRequest) -> Transaction:
    card = catalogue.held_card(db, user.id, data.user_card_id)
    _lock(db, card.id)
    existing = db.scalar(
        select(Transaction.id).where(
            Transaction.user_id == user.id, Transaction.client_key == data.client_key
        )
    )
    if existing:
        return get(db, user, existing)
    scenario = purchases.get(db, user, data.scenario_id) if data.scenario_id else None
    _check_offers(db, scenario, card, data.offer_ids)
    row = Transaction(
        user_id=user.id, user_card_id=card.id, client_key=data.client_key,
        scenario_id=scenario.id if scenario else None, offer_ids=data.offer_ids,
        facts=engine_inputs.known_facts(db, user.id),
        stated_usage=_stated_usage(db, scenario, card) if scenario else {}, replies={},
    )  # fmt: skip
    row.user_card = card
    _apply_fields(db, row, data)
    db.add(row)
    db.flush()
    if scenario and (option := _option_for(scenario, card, data.offer_ids)):
        verification.save_recommendation(db, user, row, option)
    verification.update_prediction(db, user, row, "AT_TRANSACTION")
    verification.check(db, row)
    verification.refresh_later(db, user, card.id, row.transaction_date, skip=row.id)
    return _saved(db, user, row.id)


def _saved(db: Session, user: User, transaction_id: UUID) -> Transaction:
    db.commit()
    db.expire_all()
    return get(db, user, transaction_id)


def _forget_cap_replies(row: Transaction) -> None:
    """Those questions name an amount that no longer holds after a change."""
    row.replies = {k: v for k, v in row.replies.items() if not k.startswith("CAP_REACHED:")}


def update(db: Session, user: User, transaction_id: UUID, data: s.TransactionFields) -> Transaction:
    row = get(db, user, transaction_id)
    old_card, old_day = row.user_card, row.transaction_date
    card = old_card
    if data.user_card_id != old_card.id:
        card = catalogue.held_card(db, user.id, data.user_card_id)
        row.stated_usage = {}
    _lock(db, old_card.id, card.id)
    scenario = purchases.get(db, user, row.scenario_id) if row.scenario_id else None
    _check_offers(db, scenario, card, data.offer_ids)
    if data.amount_charged < verification.refunded_amount(row):
        raise field_error("amount_charged", "This is less than the refund you recorded")
    if any(item.adjustment_date < data.transaction_date for item in row.adjustments):
        raise field_error("transaction_date", "A refund you recorded is dated before this day")
    if any(item.credited_on < data.transaction_date for item in row.actual_rewards):
        raise field_error("transaction_date", "Rewards you recorded are dated before this day")
    row.user_card, row.offer_ids = card, data.offer_ids
    _apply_fields(db, row, data)
    _forget_cap_replies(row)
    db.flush()
    verification.update_prediction(db, user, row, "REVISED_FACTS")
    if verification.units_differ(row):
        db.rollback()
        raise field_error(
            "user_card_id", "This card pays rewards in another unit. Delete the rewards you entered first"
        )
    verification.check(db, row)
    first_day = min(old_day, row.transaction_date)
    for card_id in {old_card.id, card.id}:
        verification.refresh_later(db, user, card_id, first_day, skip=row.id)
    return _saved(db, user, row.id)


def remove(db: Session, user: User, transaction_id: UUID) -> None:
    row = get(db, user, transaction_id)
    _lock(db, row.user_card_id)
    card_id, day = row.user_card_id, row.transaction_date
    traces = [p.trace_id for p in row.predictions if p.kind != "AT_RECOMMENDATION"]
    db.execute(delete(Transaction).where(Transaction.id == row.id))
    db.expire_all()
    db.execute(delete(CalculationTrace).where(CalculationTrace.id.in_(traces)))
    verification.refresh_later(db, user, card_id, day)
    db.commit()


# --- Refunds, rewards and answers -------------------------------------------------------------------


def _changed(db: Session, user: User, row: Transaction, kind: str) -> Transaction:
    _forget_cap_replies(row)
    db.flush()
    verification.update_prediction(db, user, row, kind)
    verification.check(db, row)
    verification.refresh_later(db, user, row.user_card_id, row.transaction_date, skip=row.id)
    return _saved(db, user, row.id)


def add_adjustment(db: Session, user: User, transaction_id: UUID, data: s.AdjustmentRequest) -> Transaction:
    row = get(db, user, transaction_id)
    _lock(db, row.user_card_id)
    left = row.amount_charged - verification.refunded_amount(row)
    if left <= 0:
        raise Conflict("This purchase is already fully refunded")
    if data.amount > left:
        raise field_error("amount", f"Only {format_inr(left)} of this purchase is left")
    _check_day(row, data.adjustment_date, "adjustment_date")
    row.adjustments.append(TransactionAdjustment(**data.model_dump()))
    return _changed(db, user, row, "REVISED_ADJUSTMENT")


def remove_adjustment(db: Session, user: User, transaction_id: UUID, adjustment_id: UUID) -> Transaction:
    row = get(db, user, transaction_id)
    _lock(db, row.user_card_id)
    item = next((a for a in row.adjustments if a.id == adjustment_id), None)
    if item is None:
        raise NotFound("Refund not found")
    row.adjustments.remove(item)
    return _changed(db, user, row, "REVISED_ADJUSTMENT")


def _check_day(row: Transaction, day: date, field: str, days_ahead: int = 0) -> None:
    if day < row.transaction_date:
        raise field_error(field, "This is before the purchase")
    if day > today_ist() + timedelta(days=days_ahead):
        raise field_error(field, "This date is in the future")


def add_actual_reward(
    db: Session, user: User, transaction_id: UUID, data: s.ActualRewardRequest
) -> Transaction:
    row = get(db, user, transaction_id)
    _lock(db, row.user_card_id)
    current = current_prediction(row)
    if current and data.unit != current.reward_unit:
        raise field_error("unit", "This card pays its rewards in another unit")
    if row.actual_rewards and row.actual_rewards[0].reward_unit != data.unit:
        raise field_error("unit", "Your earlier entry for this purchase uses another unit")
    _check_day(row, data.credited_on, "credited_on", days_ahead=7)
    same = any((a.quantity, a.credited_on) == (data.quantity, data.credited_on) for a in row.actual_rewards)
    if same and not data.is_separate:
        raise Conflict("You already recorded the same rewards on this date", code="DUPLICATE_REWARD")
    row.actual_rewards.append(
        ActualReward(reward_unit=data.unit, quantity=data.quantity, credited_on=data.credited_on)
    )
    if data.unchanged:
        row.replies = {**row.replies, "EMI_CONVERTED": "NO", "REFUNDED": "NO"}
    if data.reported_mcc:
        row.reported_mcc = data.reported_mcc
    return _changed(db, user, row, "REVISED_FACTS")


def remove_actual_reward(db: Session, user: User, transaction_id: UUID, reward_id: UUID) -> Transaction:
    row = get(db, user, transaction_id)
    _lock(db, row.user_card_id)
    item = next((a for a in row.actual_rewards if a.id == reward_id), None)
    if item is None:
        raise NotFound("Entry not found")
    row.actual_rewards.remove(item)
    return _changed(db, user, row, "REVISED_FACTS")


def recheck(db: Session, user: User, transaction_id: UUID) -> Transaction:
    """Checks again with today's date and the terms as we know them now."""
    row = get(db, user, transaction_id)
    _lock(db, row.user_card_id)
    verification.update_prediction(db, user, row, "REVISED_RULE_CORRECTION")
    verification.check(db, row)
    return _saved(db, user, row.id)


def reconciliation(db: Session, user: User, report_id: UUID) -> tuple[Transaction, RewardReconciliation]:
    row = db.scalar(
        select(RewardReconciliation)
        .join(Transaction, Transaction.id == RewardReconciliation.transaction_id)
        .where(RewardReconciliation.id == report_id, Transaction.user_id == user.id)
    )
    if row is None:
        raise NotFound("Report not found")
    return get(db, user, row.transaction_id), row


def answer(db: Session, user: User, report_id: UUID, answers: dict[str, s.Reply]) -> Transaction:
    transaction, report = reconciliation(db, user, report_id)
    if report.id != transaction.reconciliations[-1].id:
        raise Conflict("There is a newer report for this purchase. Reload the page")
    asked = {q["key"] for q in report.report["questions"]}
    if unknown := set(answers) - asked:
        raise field_error("answers", f"This report does not ask {sorted(unknown)[0]}")
    _lock(db, transaction.user_card_id)
    transaction.replies = {**transaction.replies, **answers}
    db.flush()
    verification.update_prediction(db, user, transaction, "REVISED_FACTS")
    verification.check(db, transaction)
    return _saved(db, user, transaction.id)


# --- Reading ----------------------------------------------------------------------------------------


def group_of(row: Transaction, today: date) -> s.Group:
    latest = row.reconciliations[-1]
    if latest.status == "AWAITING_REWARDS":
        prediction = current_prediction(row)
        return "OVERDUE" if prediction and today > prediction.expected_post_by else "AWAITING"
    if latest.status == "INSUFFICIENT_INFORMATION":
        return "NOT_COVERED" if "NO_VERIFIED_RULES" in latest.causes else "NEEDS_ANSWER"
    if latest.status == "NEEDS_INVESTIGATION" and latest.report["ask_bank"]:
        return "ASK_BANK"
    return "CHECKED"


def _labels(db: Session) -> dict[str, str]:
    return {c.key: c.label for c in merchants.categories(db)}


def _summary(row: Transaction, labels: dict[str, str], today: date) -> s.TransactionSummary:
    prediction, latest = current_prediction(row), row.reconciliations[-1]
    unit = prediction.reward_unit if prediction else None
    if unit is None and row.actual_rewards:
        unit = row.actual_rewards[0].reward_unit
    return s.TransactionSummary(
        id=row.id, transaction_date=row.transaction_date, merchant_name=row.merchant_name, product=row.product,
        category_label=labels.get(row.category, row.category),
        card=engine_inputs.card_ref(row.user_card.card_product),
        card_name=row.user_card.nickname or row.user_card.card_product.name,
        amount_charged=row.amount_charged, unit=unit, expected=prediction.expected if prediction else None,
        actual=latest.actual, post_by=prediction.expected_post_by if prediction else None,
        status=latest.status, group=group_of(row, today),
    )  # fmt: skip


def listing(
    db: Session, user: User, *, card_id: UUID | None, status: str | None, before: UUID | None, limit: int
) -> s.TransactionPage:
    query = select(Transaction).where(Transaction.user_id == user.id)
    if card_id:
        query = query.where(Transaction.user_card_id == card_id)
    if status:
        newest = (
            select(func.max(RewardReconciliation.sequence))
            .where(RewardReconciliation.transaction_id == Transaction.id)
            .correlate(Transaction)
            .scalar_subquery()
        )
        query = query.join(
            RewardReconciliation,
            (RewardReconciliation.transaction_id == Transaction.id)
            & (RewardReconciliation.sequence == newest),
        ).where(RewardReconciliation.status == status)
    if before:
        last = get(db, user, before)
        query = query.where(
            tuple_(Transaction.transaction_date, Transaction.id) < tuple_(last.transaction_date, last.id)
        )
    order = (Transaction.transaction_date.desc(), Transaction.id.desc())
    rows = db.scalars(query.order_by(*order).options(*_ALL).limit(limit + 1)).unique().all()
    labels, today = _labels(db), today_ist()
    items = [_summary(row, labels, today) for row in rows[:limit]]
    return s.TransactionPage(items=items, next_before=items[-1].id if len(rows) > limit else None)


def audit(db: Session, user: User, per_group: int = 50) -> s.AuditResponse:
    rows = db.scalars(
        select(Transaction)
        .where(Transaction.user_id == user.id)
        .order_by(Transaction.transaction_date.desc(), Transaction.id.desc())
        .options(*_ALL)
    ).unique()  # fmt: skip
    labels, today = _labels(db), today_ist()
    found: dict[s.Group, list[s.TransactionSummary]] = {key: [] for key in GROUPS}
    for row in rows:
        item = _summary(row, labels, today)
        found[item.group].append(item)
    return s.AuditResponse(
        total=sum(len(items) for items in found.values()),
        groups=[s.GroupResponse(key=k, count=len(v), items=v[:per_group]) for k, v in found.items()],
    )


def report_response(transaction: Transaction, row: RewardReconciliation) -> s.ReportResponse:
    report = row.report
    is_latest = row.id == transaction.reconciliations[-1].id
    group = group_of(transaction, today_ist())
    headline = report["headline"]
    if is_latest and group == "OVERDUE" and row.actual is None:
        headline = "No rewards recorded yet. Did they arrive?"
    return s.ReportResponse(
        id=row.id, transaction_id=transaction.id, created_at=row.created_at, status=row.status, group=group,
        is_overdue=is_latest and group == "OVERDUE", confidence=row.confidence, causes=row.causes,
        unit=report["unit"], headline=headline, expected=row.expected, actual=row.actual,
        difference=report["difference"], explanations=report["explanations"], checked=report["checked"],
        missing=report["missing"],
        questions=[
            s.QuestionItem(key=q["key"], text=q["text"], reply=transaction.replies.get(q["key"]))
            for q in report["questions"]
        ],
        bank_message=report.get("bank_message"),
    )  # fmt: skip


def _prediction_response(db: Session, row: RewardPrediction, terms_url: str) -> s.PredictionResponse:
    prediction = verification.stored_prediction(row)
    result = prediction.result
    version = knowledge.full_version(db, row.rule_version_id)
    assert version is not None and version.valid_from is not None  # noqa: S101
    citations = knowledge.citations(db, {x.citation_id for x in result.steps if x.citation_id})
    return s.PredictionResponse(
        unit=row.reward_unit, expected=row.expected, worst=row.worst, best=row.best, value=row.reward_value,
        post_by=row.expected_post_by,
        components=[
            s.ComponentResponse.model_validate(c, from_attributes=True) for c in prediction.components
        ],
        steps=[
            StepResponse(
                kind=x.kind, title=x.title, detail=x.detail, amount=x.amount, unit=x.unit,
                source=engine_inputs.to_source(citations.get(x.citation_id) if x.citation_id else None),
            )
            for x in result.steps
        ],
        assumptions=[
            AssumptionResponse(text=a.text, key=a.key, question=a.question)
            for a in result.assumptions
        ],
        offer_credits=result.posted_offers, rules_version=version.version_number,
        rules_valid_from=version.valid_from, rules_last_verified_on=knowledge.last_verified_on(version),
        official_terms_url=terms_url,
    )  # fmt: skip


def _comparison(db: Session, user: User, row: Transaction) -> s.ComparisonLink | None:
    """Says how the purchase differs from what was compared, without judging it."""
    if row.scenario_id is None:
        return None
    scenario = purchases.get(db, user, row.scenario_id)
    order = scenario.rankings["lowest_effective_cost"]["option_keys"]
    first = next((o for o in scenario.options if order and o.option_key == order[0]), None)
    used, product = row.user_card_id, row.user_card.card_product
    notes = []
    if first and first.user_card_id != used:
        notes.append(f"The comparison put {first.card_product.name} first. You paid with {product.name}.")
    if not any(o.user_card_id == used and o.trace_id for o in scenario.options):
        notes.append(f"{product.name} was not part of the comparison.")
    price = row.original_price or row.amount_charged
    if price != scenario.amount:
        notes.append(
            f"You compared a price of {format_inr(scenario.amount)}. You entered {format_inr(price)}."
        )
    if row.category != scenario.category or row.payment_mode != scenario.payment_mode:
        notes.append("The category or the way of paying is not the one you compared.")
    said = next((p for p in row.predictions if p.kind == "AT_RECOMMENDATION"), None)
    bought = next((p for p in row.predictions if p.kind == "AT_TRANSACTION"), None)
    if said and bought:
        if said.rule_version_id != bought.rule_version_id:
            notes.append("The card's terms on the purchase date are not the ones used in the comparison.")
        if said.expected != bought.expected:
            before = words(said.reward_unit, said.expected)
            now = words(bought.reward_unit, bought.expected)
            notes.append(f"The comparison expected {before} on this card. This purchase should give {now}.")
    return s.ComparisonLink(
        scenario_id=scenario.id, recommended_card=first.card_product.name if first else None, notes=notes
    )


def describe(db: Session, user: User, row: Transaction) -> s.TransactionResponse:
    product = row.user_card.card_product
    prediction = current_prediction(row)
    merchant = db.get(Merchant, row.merchant_id) if row.merchant_id else None
    used = db.scalars(select(MerchantOffer).where(MerchantOffer.id.in_(row.offer_ids)))
    summary = _summary(row, _labels(db), today_ist())
    return s.TransactionResponse(
        **summary.model_dump(),
        created_at=row.created_at, user_card_id=row.user_card_id,
        card_is_active=row.user_card.removed_at is None, merchant_slug=merchant.slug if merchant else None,
        category=row.category, original_price=row.original_price, channel=row.channel,
        payment_mode=row.payment_mode, emi_months=row.emi_months, reported_mcc=row.reported_mcc, note=row.note,
        offers=[s.OfferChoice(id=o.id, title=o.title, kind=o.offer_type) for o in used],
        refunded=(back := verification.refunded_amount(row)), refundable=row.amount_charged - back,
        prediction=_prediction_response(
            db, prediction, product.official_terms_url or product.official_product_url
        )
        if prediction
        else None,
        prediction_history=[
            s.PredictionEntry(
                created_at=p.created_at, kind=p.kind, label=KIND_LABELS[p.kind], expected=p.expected,
                unit=p.reward_unit, is_current=p is prediction,
            )
            for p in row.predictions
        ],
        actual_rewards=[
            s.ActualRewardResponse(
                id=a.id, quantity=a.quantity, unit=a.reward_unit, credited_on=a.credited_on
            )
            for a in row.actual_rewards
        ],
        adjustments=[s.AdjustmentResponse.model_validate(a) for a in row.adjustments],
        report=report_response(row, row.reconciliations[-1]),
        report_history=[
            s.ReportEntry(
                id=x.id, created_at=x.created_at, status=x.status, headline=x.report["headline"]
            )
            for x in reversed(row.reconciliations[:-1])
        ],
        comparison=_comparison(db, user, row),
    )  # fmt: skip
