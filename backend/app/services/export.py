"""Everything we store about one person, as plain data they can keep."""

from typing import Any

from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.core.hashing import jsonable
from app.core.timeutil import utc_now
from app.models import (
    ActualReward,
    Base,
    CalculationTrace,
    CardRecommendation,
    PurchaseOption,
    PurchaseScenario,
    Receipt,
    RewardPrediction,
    RewardReconciliation,
    RewardValuationRecord,
    SpendProfile,
    Transaction,
    TransactionAdjustment,
    User,
    UserCard,
    UserConsent,
    UserFact,
)

# Tables with a user_id, and tables that belong to one of those.
OWNED: dict[str, type[Base]] = {
    "consents": UserConsent, "facts": UserFact, "cards": UserCard, "comparisons": PurchaseScenario,
    "point_values": RewardValuationRecord, "purchases": Transaction, "monthly_spending": SpendProfile,
    "card_advice": CardRecommendation, "receipts": Receipt, "calculations": CalculationTrace,
}  # fmt: skip
PARTS: dict[str, tuple[type[Base], type[Base], str]] = {
    "comparison_results": (PurchaseOption, PurchaseScenario, "scenario_id"),
    "refunds": (TransactionAdjustment, Transaction, "transaction_id"),
    "expected_rewards": (RewardPrediction, Transaction, "transaction_id"),
    "received_rewards": (ActualReward, Transaction, "transaction_id"),
    "reward_checks": (RewardReconciliation, Transaction, "transaction_id"),
}
INTERNAL = {"user_id", "password_hash", "storage_key", "input_hash", "basis_hash", "client_key"}


def _plain(row: Base) -> dict[str, Any]:
    columns = inspect(type(row)).column_attrs
    return {c.key: jsonable(getattr(row, c.key)) for c in columns if c.key not in INTERNAL}


def export(db: Session, user: User) -> dict[str, Any]:
    result: dict[str, Any] = {"exported_at": utc_now().isoformat(), "profile": _plain(user)}
    for name, model in OWNED.items():
        table = model.__table__
        rows = db.scalars(select(model).where(table.c.user_id == user.id).order_by(*table.primary_key))
        result[name] = [_plain(row) for row in rows.unique()]
    for name, (model, parent, link) in PARTS.items():
        table, owner = model.__table__, parent.__table__
        query = select(model).join(owner, table.c[link] == owner.c.id).where(owner.c.user_id == user.id)
        result[name] = [_plain(row) for row in db.scalars(query.order_by(*table.primary_key)).unique()]
    names = {
        row.id: row.card_product.name
        for row in db.scalars(select(UserCard).where(UserCard.user_id == user.id))
    }
    for card in result["cards"]:
        card["name"] = next(name for key, name in names.items() if str(key) == card["id"])
    return result
