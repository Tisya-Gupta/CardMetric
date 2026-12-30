from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query

from app.api.dependencies.auth import CurrentUser, Db, rate_limit
from app.schemas import transactions as s
from app.services import transactions as service

router = APIRouter(prefix="/transactions", tags=["transactions"])
Status = Literal[
    "AWAITING_REWARDS", "MATCHED", "EXPLAINED_DIFFERENCE", "NEEDS_INVESTIGATION",
    "INSUFFICIENT_INFORMATION", "INVALIDATED_BY_REFUND",
]  # fmt: skip
writes = rate_limit("transactions", 120)


@router.post("", status_code=201, dependencies=[writes])
def record(data: s.RecordRequest, user: CurrentUser, db: Db) -> s.TransactionResponse:
    return service.describe(db, user, service.record(db, user, data))


@router.get("")
def list_transactions(
    user: CurrentUser, db: Db, card_id: UUID | None = None, status: Status | None = None,
    before: UUID | None = None, limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> s.TransactionPage:  # fmt: skip
    return service.listing(db, user, card_id=card_id, status=status, before=before, limit=limit)


@router.get("/{transaction_id}")
def read(transaction_id: UUID, user: CurrentUser, db: Db) -> s.TransactionResponse:
    return service.describe(db, user, service.get(db, user, transaction_id))


@router.patch("/{transaction_id}", dependencies=[writes])
def update(
    transaction_id: UUID, data: s.TransactionFields, user: CurrentUser, db: Db
) -> s.TransactionResponse:
    return service.describe(db, user, service.update(db, user, transaction_id, data))


@router.delete("/{transaction_id}", status_code=204)
def remove(transaction_id: UUID, user: CurrentUser, db: Db) -> None:
    service.remove(db, user, transaction_id)


@router.post("/{transaction_id}/adjustments", status_code=201, dependencies=[writes])
def add_adjustment(
    transaction_id: UUID, data: s.AdjustmentRequest, user: CurrentUser, db: Db
) -> s.TransactionResponse:
    return service.describe(db, user, service.add_adjustment(db, user, transaction_id, data))


@router.delete("/{transaction_id}/adjustments/{adjustment_id}")
def remove_adjustment(
    transaction_id: UUID, adjustment_id: UUID, user: CurrentUser, db: Db
) -> s.TransactionResponse:
    return service.describe(db, user, service.remove_adjustment(db, user, transaction_id, adjustment_id))


@router.post("/{transaction_id}/actual-rewards", status_code=201, dependencies=[writes])
def add_actual_reward(
    transaction_id: UUID, data: s.ActualRewardRequest, user: CurrentUser, db: Db
) -> s.TransactionResponse:
    return service.describe(db, user, service.add_actual_reward(db, user, transaction_id, data))


@router.delete("/{transaction_id}/actual-rewards/{reward_id}")
def remove_actual_reward(
    transaction_id: UUID, reward_id: UUID, user: CurrentUser, db: Db
) -> s.TransactionResponse:
    return service.describe(db, user, service.remove_actual_reward(db, user, transaction_id, reward_id))
