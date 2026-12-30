"""Describes how well the held cards fit the spending we know about."""

from collections import Counter, defaultdict
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.money import ZERO, q2
from app.engines.portfolio import engine
from app.engines.portfolio.models import Context
from app.engines.purchase.models import CardInput
from app.models import CardProduct, User
from app.repositories import knowledge
from app.schemas import portfolio as s
from app.services import catalogue, engine_inputs, spending

MISSED_SHOWN = 5


def _share(part: Decimal, total: Decimal) -> Decimal:
    return q2(part * 100 / total) if total else ZERO


def spending_analysis(db: Session, user: User, months: int) -> s.SpendingAnalysisResponse:
    data = spending.basis(db, user, months)
    group_of = {key: c.portfolio_group for key, c in spending.categories(db).items()}
    recorded: dict[str, Decimal] = defaultdict(lambda: ZERO)
    declared: dict[str, Decimal] = defaultdict(lambda: ZERO)
    counts: Counter[str] = Counter()
    for _, spend in data.recorded:
        recorded[group_of[spend.category]] += spend.amount
        counts[group_of[spend.category]] += 1
    for spend in data.declared:
        declared[group_of[spend.category]] += spend.amount
    total = sum(recorded.values(), ZERO) + sum(declared.values(), ZERO)
    return s.SpendingAnalysisResponse(
        basis=spending.describe_basis(data),
        total=total,
        groups=[
            s.SpendGroup(
                group=key, label=label, recorded_amount=recorded[key], declared_amount=declared[key],
                amount=recorded[key] + declared[key], recorded_purchases=counts[key],
                share=_share(recorded[key] + declared[key], total),
            )
            for key, label in spending.GROUP_LABELS.items()
        ],
    )  # fmt: skip


def insights(db: Session, user: User, months: int) -> s.InsightsResponse:
    data = spending.basis(db, user, months)
    held = [card.card_product for card in catalogue.active_cards(db, user.id)]
    used = {row.user_card.card_product_id: row.user_card.card_product for row, _ in data.recorded}
    products = {p.id: p for p in [*held, *used.values()]}
    refs = {p.slug: engine_inputs.card_ref(p) for p in products.values()}
    rules = knowledge.rule_sets_on(db, [p.id for p in held], data.last)
    result = s.InsightsResponse(
        basis=spending.describe_basis(data), cards_held=len(held),
        cards_without_rules=[refs[p.slug] for p in held if p.id not in rules],
        categories=[], usage=[], overlaps=[], missed=None,
    )  # fmt: skip
    if data.sufficiency == "NONE":
        return result

    context = Context(day=data.last, gst=knowledge.gst_on(db, data.last))
    preference, answers = engine_inputs.preference_of(user), engine_inputs.known_facts(db, user.id)
    cards = [engine_inputs.card_input(p, rules[p.id]) for p in held if p.id in rules]
    found = engine.coverage(data.spends, cards, context, preference, answers)
    labels = {key: c.label for key, c in spending.categories(db).items()}

    purchases: dict[str, Counter[str]] = defaultdict(Counter)
    for row, spend in data.recorded:
        purchases[spend.category][row.user_card.card_product.slug] += 1
    result.categories = [
        s.CategoryInsight(
            category=item.category, label=labels[item.category], amount=item.amount,
            recorded_purchases=purchases[item.category].total(),
            # Cards that return the same as the best one count as best too.
            on_best_card=sum(
                purchases[item.category][r.card_slug]
                for r in item.returns
                if r.value > 0 and r.value == item.returns[0].value
            ),
            returns=[
                s.CardReturn(card=refs[r.card_slug], value=r.value, percent=r.percent) for r in item.returns
            ],
        )
        for item in found
    ]  # fmt: skip
    result.usage = _usage(data, refs)
    result.overlaps = [
        s.Overlap(cards=[refs[a], refs[b]], categories=[labels[c] for c in shared])
        for (a, b), shared in engine.overlaps(found).items()
    ]
    result.missed = _missed(db, data, held, products, context, preference, answers) if len(held) > 1 else None
    return result


def _usage(data: spending.Basis, refs) -> list[s.CardUsage]:
    amounts: dict[str, Decimal] = defaultdict(lambda: ZERO)
    counts: Counter[str] = Counter()
    for row, spend in data.recorded:
        slug = row.user_card.card_product.slug
        amounts[slug] += spend.amount
        counts[slug] += 1
    total = sum(amounts.values(), ZERO)
    return [
        s.CardUsage(card=refs[slug], purchases=counts[slug], amount=amount, share=_share(amount, total))
        for slug, amount in sorted(amounts.items(), key=lambda pair: -pair[1])
    ]


def _missed(
    db: Session, data: spending.Basis, held: list[CardProduct], products: dict[UUID, CardProduct],
    context: Context, preference, answers,
) -> s.Missed:  # fmt: skip
    """Compares each purchase with the held cards under the rules of its own date."""
    held_ids = {p.id for p in held}
    by_day: dict = {}
    items: list[tuple] = []
    for row, spend in data.recorded:
        day = row.transaction_date
        if day not in by_day:
            by_day[day] = knowledge.rule_sets_on(db, list(products), day)
        cards: list[CardInput] = [
            engine_inputs.card_input(products[product_id], rules)
            for product_id, rules in by_day[day].items()
            if product_id in held_ids or product_id == row.user_card.card_product_id
        ]
        items.append((spend, row.user_card.card_product.slug, cards))
    results = engine.compare_used(items, context, preference, answers)
    by_slug = {p.slug: p for p in products.values()}
    rows = [
        s.MissedOpportunity(
            transaction_id=row.id, merchant_name=row.merchant_name, product=row.product,
            transaction_date=row.transaction_date, amount=spend.amount,
            card=engine_inputs.card_ref(row.user_card.card_product), value=item.value,
            better_card=engine_inputs.card_ref(by_slug[item.better_card]), better_value=item.better_value,
            extra=item.extra,
        )
        for (row, spend), item in zip(data.recorded, results, strict=True)
        if item and item.better_card
    ]  # fmt: skip
    rows.sort(key=lambda r: -r.extra)
    skipped = sum(item is None for item in results)
    return s.Missed(
        total=sum((r.extra for r in rows), ZERO), count=len(rows), compared=len(results) - skipped,
        not_compared=skipped, items=rows[:MISSED_SHOWN],
    )  # fmt: skip
