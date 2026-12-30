"""Stores what a recorded purchase should earn, and checks it against what the user received."""

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID, uuid5

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.hashing import content_hash, jsonable
from app.core.money import ZERO
from app.core.timeutil import today_ist
from app.engines.purchase.models import ENGINE_VERSION, CapUsage, Offer, Purchase
from app.engines.reconciliation import reconcile as r
from app.engines.reconciliation.models import Bought, NextRules, Prediction, Reconciliation
from app.engines.reconciliation.predict import card_unit, predict
from app.engines.rules.models import RuleSet
from app.models import (
    CalculationTrace,
    CardProduct,
    CardRuleVersion,
    Merchant,
    MerchantOffer,
    PurchaseOption,
    RewardPrediction,
    RewardReconciliation,
    SpendCategory,
    Transaction,
    User,
)
from app.repositories import knowledge, offers
from app.services import engine_inputs, purchases, recorded_usage
from app.services.recorded_usage import current_prediction

DISCOUNT_NAMESPACE = UUID("0b0f3a0e-1f86-4c3e-8f0c-3f6d8a2f2c55")
BOUNDARY_DAYS = 15  # a purchase can post, and be rated, some days after it was made


# --- Predictions ------------------------------------------------------------------------------------


def _received_offers(db: Session, transaction: Transaction) -> tuple[Offer, ...]:
    """The discount the user really got, and credits promised by the offers they used."""
    rows = db.scalars(select(MerchantOffer).where(MerchantOffer.id.in_(transaction.offer_ids))).all()
    used = [
        o.model_copy(update={"conditions": (), "once_per_card": False}) for o in offers.to_engine(rows, {})
    ]
    instant = [o for o in used if o.offer_type == "INSTANT_DISCOUNT"]
    price = transaction.original_price or transaction.amount_charged
    discount = Offer(
        id=uuid5(DISCOUNT_NAMESPACE, str(transaction.id)),
        title=" and ".join(o.title for o in instant) or "Discount you received",
        offer_type="INSTANT_DISCOUNT", value_type="FLAT", value=price - transaction.amount_charged,
        card_rewards_policy=next(
            (o.card_rewards_policy for o in instant if o.card_rewards_policy != "REWARDS_ON_NET"), "REWARDS_ON_NET"
        ),
    )  # fmt: skip
    credits = tuple(o for o in used if o.offer_type == "POSTED_CASHBACK")
    return (*([discount] if discount.value or instant else []), *credits)


def _usage(db: Session, transaction: Transaction, rules: RuleSet) -> dict[str, CapUsage]:
    recorded = recorded_usage.cap_usage(
        db, transaction.user_card, rules, transaction.transaction_date, before=transaction
    )
    for key, used in transaction.stated_usage.items():
        if key in recorded:
            recorded[key] = CapUsage(used=max(Decimal(used), recorded[key].used), confirmed=True)
    return recorded


def refunded_amount(transaction: Transaction) -> Decimal:
    return sum((item.amount for item in transaction.adjustments), ZERO)


def is_fully_refunded(transaction: Transaction) -> bool:
    return refunded_amount(transaction) >= transaction.amount_charged


def expectation(db: Session, user: User, transaction: Transaction) -> tuple[RuleSet, Prediction] | None:
    """What the rules of the purchase date give. None when we have no verified rules for that day."""
    product, day = transaction.user_card.card_product, transaction.transaction_date
    rules = knowledge.rule_sets_on(db, [product.id], day).get(product.id)
    category = db.get(SpendCategory, transaction.category)
    if rules is None or category is None:
        return None
    merchant = db.get(Merchant, transaction.merchant_id) if transaction.merchant_id else None
    mcc = transaction.reported_mcc
    purchase = Purchase(
        amount=transaction.original_price or transaction.amount_charged, purchase_date=day,
        merchant_slug=merchant.slug if merchant else None, category=category.key,
        channel=transaction.channel, txn_type=category.txn_type, payment_mode=transaction.payment_mode,
        emi_months=transaction.emi_months,
        mccs=r.confirmed_mcc(mcc) if mcc else engine_inputs.evidence_of(merchant),
        answers=_facts(transaction),
    )  # fmt: skip
    bought = Bought(
        purchase=purchase,
        card=engine_inputs.card_input(product, rules, _usage(db, transaction, rules)),
        offers=_received_offers(db, transaction),
        refunded=refunded_amount(transaction),
        preference=engine_inputs.preference_of(user),
        gst=knowledge.gst_on(db, day),
    )
    return rules, predict(bought)


def _facts(transaction: Transaction) -> dict[str, bool]:
    answered = {
        key: reply == "YES"
        for key, reply in transaction.replies.items()
        if key.startswith("FACT:") and reply != "NOT_SURE"
    }
    return {**transaction.facts, **answered}


def save_recommendation(db: Session, user: User, transaction: Transaction, option: PurchaseOption) -> None:
    """Keeps what the comparison said about this card, with the same stored calculation."""
    result = purchases.stored(option)
    if result is None or option.rule_version_id is None or option.trace_id is None:
        return
    version = knowledge.full_version(db, option.rule_version_id)
    assert version is not None  # noqa: S101
    content = knowledge.content_from_version(version)
    unit = card_unit(content)
    totals = [
        sum((line.granted for line in mode.earn_lines if line.unit == unit), ZERO)
        for mode in result.modes.values()
    ]
    lags = {rule.rule_key: rule.posting_lag_days for rule in content.earn_rules}
    lines = [line for line in result.expected.earn_lines if line.unit == unit]
    transaction.predictions.append(
        RewardPrediction(
            sequence=len(transaction.predictions) + 1, kind="AT_RECOMMENDATION",
            rule_version_id=option.rule_version_id, reward_unit=unit,
            expected=sum((line.granted for line in lines), ZERO), worst=min(totals), best=max(totals),
            reward_value=result.expected.reward_value - result.expected.posted_offers, components=[],
            expected_post_by=transaction.transaction_date
            + timedelta(days=max((lags[line.rule_key] for line in lines), default=0)),
            trace_id=option.trace_id,
        )
    )  # fmt: skip


def update_prediction(db: Session, user: User, transaction: Transaction, kind: str) -> bool:
    """Adds a prediction when the expected rewards or the rules behind them changed."""
    found = expectation(db, user, transaction)
    if found is None:
        return False
    rules, prediction = found
    current = current_prediction(transaction)
    components = jsonable(prediction.components)
    if current and (current.rule_version_id, current.components) == (rules.version_id, components):
        same = (current.expected, current.worst, current.best, current.expected_post_by)
        if same == (prediction.expected, prediction.worst, prediction.best, prediction.post_by):
            return False
    trace = jsonable(prediction)
    calculation = CalculationTrace(
        user_id=user.id, engine_version=ENGINE_VERSION, trace=trace, trace_hash=content_hash(trace)
    )
    if current is None:
        kind = "AT_TRANSACTION"
    transaction.predictions.append(
        RewardPrediction(
            sequence=len(transaction.predictions) + 1, kind=kind, rule_version_id=rules.version_id,
            reward_unit=prediction.unit, expected=prediction.expected, worst=prediction.worst,
            best=prediction.best, reward_value=prediction.value, components=components,
            expected_post_by=prediction.post_by, calculation=calculation,
        )
    )  # fmt: skip
    db.flush()
    return True


def stored_prediction(row: RewardPrediction) -> Prediction:
    return Prediction.model_validate(row.calculation.trace)


# --- Checking ---------------------------------------------------------------------------------------


def _other_rules(db: Session, transaction: Transaction) -> list[NextRules]:
    """Rules that started just after the purchase, and other network versions of the same card."""
    product, day = transaction.user_card.card_product, transaction.transaction_date
    found = []
    start = db.scalar(
        select(CardRuleVersion.valid_from)
        .where(
            CardRuleVersion.card_product_id == product.id,
            CardRuleVersion.status == "PUBLISHED",
            CardRuleVersion.valid_from > day,
            CardRuleVersion.valid_from <= day + timedelta(days=BOUNDARY_DAYS),
        )
        .order_by(CardRuleVersion.valid_from)
        .limit(1)
    )
    if start:
        text = f"{start.day} {start:%B %Y}"
        found.append(
            NextRules(
                code="RULE_VERSION_BOUNDARY", key=f"POSTED_FROM:{start}",
                question=f"Does your statement show this purchase on {text} or later?",
                explanation=f"The card's terms changed on {text}. What you received matches the new terms.",
                rules=knowledge.rule_sets_on(db, [product.id], start)[product.id],
                card_slug=product.slug, network=product.network,
            )
        )  # fmt: skip
    siblings = db.scalars(
        select(CardProduct).where(
            CardProduct.issuer_id == product.issuer_id, CardProduct.name == product.name,
            CardProduct.id != product.id,
        )
    ).all()  # fmt: skip
    rules = knowledge.rule_sets_on(db, [s.id for s in siblings], day)
    for sibling in siblings:
        if sibling.id in rules:
            name = f"{sibling.name} {sibling.network.title()}"
            found.append(
                NextRules(
                    code="WRONG_VARIANT", key=f"VARIANT:{sibling.slug}",
                    question=f"Is your card the {name} version?",
                    explanation=f"What you received matches the terms of {name}.",
                    rules=rules[sibling.id], card_slug=sibling.slug, network=sibling.network,
                )
            )  # fmt: skip
    return found


def units_differ(transaction: Transaction) -> bool:
    row = current_prediction(transaction)
    return row is not None and any(a.reward_unit != row.reward_unit for a in transaction.actual_rewards)


def check(db: Session, transaction: Transaction, today: date | None = None) -> RewardReconciliation:
    """Runs one check and stores it after the earlier ones."""
    today = today or today_ist()
    row = current_prediction(transaction)
    product = transaction.user_card.card_product
    unit = row.reward_unit if row else "POINTS"
    actuals = [item.quantity for item in transaction.actual_rewards]
    others: Sequence[NextRules] = ()
    if is_fully_refunded(transaction):
        outcome = r.refunded(sum(actuals, ZERO) if actuals else None, unit)
    elif row is None:
        outcome = Reconciliation(
            status="INSUFFICIENT_INFORMATION", causes=("NO_VERIFIED_RULES",),
            actual=sum(actuals, ZERO) if actuals else None,
            headline="We have no verified terms for this card on this date, so we can't say what to expect.",
        )  # fmt: skip
    elif units_differ(transaction):
        outcome = Reconciliation(
            status="INSUFFICIENT_INFORMATION", causes=("UNIT_MISMATCH",),
            headline="What you entered is in another unit than this card pays.",
            missing=("Delete the rewards you entered and add them again.",),
        )  # fmt: skip
    else:
        others = _other_rules(db, transaction) if actuals else ()
        replies = {
            key: reply for key, reply in transaction.replies.items() if reply in ("YES", "NO", "NOT_SURE")
        }
        outcome = r.reconcile(stored_prediction(row), actuals, replies, today, others)  # type: ignore[arg-type]
    report = jsonable(outcome)
    report["unit"] = unit
    if outcome.ask_bank and row:
        report["bank_message"] = r.bank_message(
            day=transaction.transaction_date, paid=transaction.amount_charged, shop=transaction.merchant_name,
            card=f"{product.issuer.name} {product.name}", unit=unit, expected=row.expected,
            actual=outcome.actual or ZERO,
        )  # fmt: skip
    result = RewardReconciliation(
        prediction_id=row.id if row else None, sequence=len(transaction.reconciliations) + 1,
        status=outcome.status, confidence=outcome.confidence, causes=list(outcome.causes),
        expected=row.expected if row else None, actual=outcome.actual, report=report,
        engine_version=ENGINE_VERSION,
    )  # fmt: skip
    transaction.reconciliations.append(result)
    db.flush()
    return result


def refresh_later(db: Session, user: User, card_id: UUID, day: date, skip: UUID | None = None) -> None:
    """A purchase entered, changed or removed late can shift the limit left for later purchases."""
    rows = db.scalars(
        select(Transaction)
        .where(Transaction.user_card_id == card_id, Transaction.transaction_date >= day)
        .order_by(Transaction.transaction_date, Transaction.id)
    ).all()
    for row in rows:
        prediction = current_prediction(row)
        if row.id == skip or prediction is None or not any(c["cap_key"] for c in prediction.components):
            continue
        if update_prediction(db, user, row, "REVISED_CAP_ALLOCATION"):
            check(db, row)


def apply_new_rules(db: Session, card_product_id: UUID, first_day: date, last_day: date | None) -> int:
    """After a correction or late change, adds a new expectation next to the original one."""
    query = (
        select(Transaction)
        .join(Transaction.user_card)
        .where(Transaction.transaction_date >= first_day)
        .where(Transaction.user_card.has(card_product_id=card_product_id))
        .order_by(Transaction.transaction_date, Transaction.id)
    )
    if last_day:
        query = query.where(Transaction.transaction_date < last_day)
    changed = 0
    for row in db.scalars(query).unique():
        user = db.get(User, row.user_id)
        assert user is not None  # noqa: S101
        if update_prediction(db, user, row, "REVISED_RULE_CORRECTION"):
            check(db, row)
            changed += 1
    return changed
